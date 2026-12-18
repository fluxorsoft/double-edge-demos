#!/usr/bin/env bash
# Lists anything left from the demo, by tag and by name. Empty means clean.
. "$(dirname "$0")/env.sh"
echo "== tagged purpose=whitepaper-demo (any type)"
$A resourcegroupstaggingapi get-resources --tag-filters Key=purpose,Values=whitepaper-demo --query 'ResourceTagMappingList[].ResourceARN' --output text | sed -E 's/[0-9]{12}/<account>/g'
echo "== instances (not terminated)"; $A ec2 describe-instances --filters Name=tag:Name,Values=$NAME Name=instance-state-name,Values=pending,running,stopping,stopped --query 'Reservations[].Instances[].InstanceId' --output text
echo "== volumes";        $A ec2 describe-volumes --filters Name=tag:Name,Values=$NAME --query 'Volumes[].VolumeId' --output text
echo "== security groups"; $A ec2 describe-security-groups --filters Name=group-name,Values=$NAME-sg --query 'SecurityGroups[].GroupId' --output text
echo "== key pairs";      $A ec2 describe-key-pairs --filters Name=key-name,Values=$NAME-key --query 'KeyPairs[].KeyName' --output text
echo "== roles";          $A iam list-roles --query "Roles[?starts_with(RoleName,'$NAME')].RoleName" --output text
echo "== instance profiles"; $A iam list-instance-profiles --query "InstanceProfiles[?starts_with(InstanceProfileName,'$NAME')].InstanceProfileName" --output text
echo "== guardrails";     $A bedrock list-guardrails --query "guardrails[?starts_with(name,'$NAME')].name" --output text
echo "== end of list"
