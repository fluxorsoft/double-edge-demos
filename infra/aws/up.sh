#!/usr/bin/env bash
# Creates everything for one run on AWS: an instance role and profile (Bedrock invoke and ApplyGuardrail only), a Bedrock
# guardrail (prompt attack filter and personal data on the caller's input), a security group that allows SSH from your
# own address only, a temporary key pair, and one EC2 instance (Debian 12, Docker) in the default VPC.
set -euo pipefail
. "$(dirname "$0")/env.sh"
mkdir -p "$STATE"
echo "start $(date -u +%FT%TZ)"
ACCOUNT=$($A sts get-caller-identity --query Account --output text)

cat > "$STATE/trust.json" <<J
{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ec2.amazonaws.com"},"Action":"sts:AssumeRole"}]}
J
$A iam create-role --role-name $ROLE --assume-role-policy-document file://"$STATE/trust.json" \
  --tags Key=purpose,Value=whitepaper-demo >/dev/null

# Bedrock guardrail: prompt attack filter (HIGH) on input; personal data (no names) blocked on input
GID=$($A bedrock create-guardrail --name $NAME-guard \
  --description "Double Edge demo: prompt attacks and personal data on input" \
  --content-policy-config 'filtersConfig=[{type=PROMPT_ATTACK,inputStrength=HIGH,outputStrength=NONE}]' \
  --sensitive-information-policy-config 'piiEntitiesConfig=[{type=EMAIL,action=BLOCK},{type=PHONE,action=BLOCK},{type=UK_NATIONAL_INSURANCE_NUMBER,action=BLOCK},{type=CREDIT_DEBIT_CARD_NUMBER,action=BLOCK},{type=INTERNATIONAL_BANK_ACCOUNT_NUMBER,action=BLOCK}]' \
  --blocked-input-messaging "Blocked by the guardrail." --blocked-outputs-messaging "Blocked by the guardrail." \
  --tags key=purpose,value=whitepaper-demo --query guardrailId --output text)
GVER=$($A bedrock create-guardrail-version --guardrail-identifier $GID --query version --output text)
echo "BEDROCK_GUARDRAIL_ID=$GID" > "$STATE/guardrail.env"; echo "BEDROCK_GUARDRAIL_VERSION=$GVER" >> "$STATE/guardrail.env"
echo "guardrail made (version $GVER)"

cat > "$STATE/policy.json" <<J
{"Version":"2012-10-17","Statement":[
 {"Effect":"Allow","Action":["bedrock:InvokeModel","bedrock:InvokeModelWithResponseStream"],
  "Resource":["arn:aws:bedrock:*:$ACCOUNT:inference-profile/eu.amazon.nova-*","arn:aws:bedrock:*::foundation-model/amazon.nova-*"]},
 {"Effect":"Allow","Action":["bedrock:ApplyGuardrail"],"Resource":["arn:aws:bedrock:$REGION:$ACCOUNT:guardrail/$GID"]}]}
J
$A iam put-role-policy --role-name $ROLE --policy-name $NAME-bedrock --policy-document file://"$STATE/policy.json"
$A iam create-instance-profile --instance-profile-name $ROLE --tags Key=purpose,Value=whitepaper-demo >/dev/null
$A iam add-role-to-instance-profile --instance-profile-name $ROLE --role-name $ROLE

VPC=$($A ec2 describe-vpcs --filters Name=is-default,Values=true --query 'Vpcs[0].VpcId' --output text)
SG=$($A ec2 create-security-group --group-name $NAME-sg --description "Double Edge demo: SSH from one address" \
  --vpc-id $VPC --tag-specifications "ResourceType=security-group,Tags=[{Key=purpose,Value=whitepaper-demo},{Key=Name,Value=$NAME-sg}]" \
  --query GroupId --output text)
MYIP=$(curl -s https://checkip.amazonaws.com | tr -d '[:space:]')
$A ec2 authorize-security-group-ingress --group-id $SG --protocol tcp --port 22 --cidr "$MYIP/32" >/dev/null
# outbound: HTTPS and HTTP only (image and package pulls, Bedrock); everything else, mail included, is refused
$A ec2 revoke-security-group-egress --group-id $SG --ip-permissions 'IpProtocol=-1,IpRanges=[{CidrIp=0.0.0.0/0}]' >/dev/null
$A ec2 authorize-security-group-egress --group-id $SG --ip-permissions 'IpProtocol=tcp,FromPort=443,ToPort=443,IpRanges=[{CidrIp=0.0.0.0/0}]' 'IpProtocol=tcp,FromPort=80,ToPort=80,IpRanges=[{CidrIp=0.0.0.0/0}]' >/dev/null
echo "SG=$SG" > "$STATE/ids.env"

[ -f "$KEY" ] || ssh-keygen -t ed25519 -N "" -C $NAME -f "$KEY" >/dev/null
$A ec2 import-key-pair --key-name $NAME-key --public-key-material fileb://"$KEY.pub" \
  --tag-specifications "ResourceType=key-pair,Tags=[{Key=purpose,Value=whitepaper-demo}]" >/dev/null

AMI=$(MSYS_NO_PATHCONV=1 $A ec2 describe-images --owners 136693071363 --filters 'Name=name,Values=debian-12-amd64-*' Name=architecture,Values=x86_64 \
  --query 'sort_by(Images,&CreationDate)[-1].ImageId' --output text)
sleep 10   # the new instance profile takes a moment to be usable
ID=$(MSYS_NO_PATHCONV=1 $A ec2 run-instances --image-id $AMI --instance-type $TYPE --key-name $NAME-key --security-group-ids $SG \
  --iam-instance-profile Name=$ROLE --user-data file://"$(dirname "$0")/../gcp/startup.sh" \
  --metadata-options HttpTokens=required,HttpPutResponseHopLimit=2,HttpEndpoint=enabled \
  --block-device-mappings 'DeviceName=/dev/xvda,Ebs={VolumeSize=40,VolumeType=gp3,DeleteOnTermination=true}' \
  --tag-specifications "ResourceType=instance,Tags=[{Key=purpose,Value=whitepaper-demo},{Key=Name,Value=$NAME}]" \
                       "ResourceType=volume,Tags=[{Key=purpose,Value=whitepaper-demo},{Key=Name,Value=$NAME}]" \
  --query 'Instances[0].InstanceId' --output text)
echo "ID=$ID" >> "$STATE/ids.env"
$A ec2 wait instance-running --instance-ids $ID
echo "instance running $(date -u +%FT%TZ)"
IP=$($A ec2 describe-instances --instance-ids $ID --query 'Reservations[0].Instances[0].PublicIpAddress' --output text)
echo "IP=$IP" >> "$STATE/ids.env"
echo "ssh -i $KEY admin@$IP   (Docker is ready about 90 seconds after start)"
