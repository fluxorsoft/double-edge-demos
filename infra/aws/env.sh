# Settings for the AWS scripts. Uses a named CLI profile (AWS_PROFILE) whose role may create the resources below.
PROFILE=${AWS_PROFILE:?set AWS_PROFILE to the CLI profile to use}
REGION=${REGION:-eu-north-1}
NAME=${NAME:-onedoorai-double-edge}
ROLE=$NAME-ec2
TYPE=${TYPE:-t3.xlarge}
STATE=${STATE:-$(dirname "$0")/.state}   # ids of what up.sh made (git-ignored)
KEY=${KEY:-$HOME/.ssh/$NAME-temp}        # a temporary SSH key for this run only; down.sh deletes it
TAGS="Key=purpose,Value=whitepaper-demo Key=Name,Value=$NAME"
A="aws --profile $PROFILE --region $REGION"
