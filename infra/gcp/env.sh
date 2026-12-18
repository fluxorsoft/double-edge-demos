# Settings for the GCP scripts. PROJECT must be set by you (never committed): export PROJECT=<your-project-id>
: "${PROJECT:?set PROJECT to your Google Cloud project id}"
REGION=${REGION:-europe-west2}
ZONE=${ZONE:-europe-west2-b}
NAME=${NAME:-dedge}
VM=$NAME-vm
SA_NAME=$NAME-vm
SA=$SA_NAME@$PROJECT.iam.gserviceaccount.com
NET=$NAME-net
SUBNET=$NAME-subnet
ARMOR_TEMPLATE=${ARMOR_TEMPLATE:-dedge-demo}
LABEL=purpose=whitepaper-demo
KEY=${KEY:-$HOME/.ssh/dedge-temp}     # a temporary SSH key for this run only; down.sh deletes it
G="gcloud --project $PROJECT --quiet"
