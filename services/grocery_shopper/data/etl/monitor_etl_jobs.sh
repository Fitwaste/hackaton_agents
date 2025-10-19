#!/bin/bash

# =============================================================================
# ETL Jobs Monitor
# Monitorea el estado de los jobs de AWS Glue
# =============================================================================

REGION="eu-west-3"
OPENFOODFACTS_JOB="grocery-shopper-openfoodfacts-etl-dev"
SUPERMARKET_JOB="grocery-shopper-supermarket-es-etl-dev"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}📊 ETL Jobs Status Monitor${NC}"
echo "========================="

# Function to get latest job run
get_latest_run() {
    local job_name=$1
    aws glue get-job-runs \
        --job-name "$job_name" \
        --region "$REGION" \
        --max-items 1 \
        --query 'JobRuns[0].{Id:Id,State:JobRunState,StartedOn:StartedOn,CompletedOn:CompletedOn}' \
        --output table
}

# Function to get job run details
get_job_details() {
    local job_name=$1
    echo -e "\n${YELLOW}🔍 $job_name${NC}"
    echo "-------------------------------------------"
    get_latest_run "$job_name"
    
    # Get error if failed
    local latest_state=$(aws glue get-job-runs \
        --job-name "$job_name" \
        --region "$REGION" \
        --max-items 1 \
        --query 'JobRuns[0].JobRunState' \
        --output text)
    
    if [ "$latest_state" = "FAILED" ]; then
        echo -e "${RED}Error details:${NC}"
        aws glue get-job-runs \
            --job-name "$job_name" \
            --region "$REGION" \
            --max-items 1 \
            --query 'JobRuns[0].ErrorMessage' \
            --output text
    fi
}

# Monitor both jobs
get_job_details "$OPENFOODFACTS_JOB"
get_job_details "$SUPERMARKET_JOB"

# Show recent S3 activity
echo -e "\n${BLUE}📁 Recent S3 Activity${NC}"
echo "===================="

DATA_BUCKET="grocery-shopper-data-dev-033995042753"
KB_BUCKET="grocery-shopper-data-kb-dev-033995042753"

echo -e "\n${YELLOW}Data Bucket (last 5 files):${NC}"
aws s3 ls "s3://$DATA_BUCKET/" --recursive --human-readable | tail -5

echo -e "\n${YELLOW}Knowledge Base Bucket (last 5 files):${NC}"
aws s3 ls "s3://$KB_BUCKET/" --recursive --human-readable | tail -5

# Summary
echo -e "\n${GREEN}📋 Quick Commands:${NC}"
echo "Start ETL pipeline: ./run_etl_pipeline.sh"
echo "Monitor logs: aws logs tail /aws-glue/python-jobs/output --follow --region $REGION"
echo "List all job runs: aws glue get-job-runs --job-name [JOB_NAME] --region $REGION"