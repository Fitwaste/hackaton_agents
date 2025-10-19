#!/bin/bash

# =============================================================================
# ETL Status Checker
# Verifica el estado de los ETL jobs y los datos en S3
# =============================================================================

# Configuration
REGION="eu-west-3"
OPENFOODFACTS_JOB="grocery-shopper-openfoodfacts-etl-dev"
SUPERMARKET_JOB="grocery-shopper-supermarket-es-etl-dev"
DATA_BUCKET="grocery-shopper-data-dev-033995042753"
KB_BUCKET="grocery-shopper-data-kb-dev-033995042753"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}ETL Pipeline Status Check${NC}"
echo "==============================="
echo "Timestamp: $(date)"
echo "Region: $REGION"
echo "==============================="

# Function to get latest job status
get_latest_job_status() {
    local job_name=$1
    aws glue get-job-runs \
        --job-name "$job_name" \
        --region "$REGION" \
        --max-items 1 \
        --query 'JobRuns[0].{State:JobRunState,Started:StartedOn,Completed:CompletedOn}' \
        --output json
}

# Check OpenFoodFacts job
echo -e "\n${YELLOW}OpenFoodFacts ETL Status:${NC}"
OFF_STATUS=$(get_latest_job_status "$OPENFOODFACTS_JOB")
echo "$OFF_STATUS" | jq -r '. | "State: \(.State) | Started: \(.Started) | Completed: \(.Completed // "N/A")"'

# Check Supermarket job  
echo -e "\n${YELLOW}Supermarket ES ETL Status:${NC}"
SUPER_STATUS=$(get_latest_job_status "$SUPERMARKET_JOB")
echo "$SUPER_STATUS" | jq -r '. | "State: \(.State) | Started: \(.Started) | Completed: \(.Completed // "N/A")"'

# Check S3 data
echo -e "\n${YELLOW}S3 Data Status:${NC}"

# Data bucket
DATA_COUNT=$(aws s3 ls "s3://$DATA_BUCKET/" --recursive | wc -l)
echo "Data bucket files: $DATA_COUNT"

# Knowledge Base bucket  
KB_COUNT=$(aws s3 ls "s3://$KB_BUCKET/" --recursive | wc -l)
echo "Knowledge Base files: $KB_COUNT"

# Show recent files
echo -e "\n${YELLOW}Recent Data Files:${NC}"
echo "Last 3 OpenFoodFacts files:"
aws s3 ls "s3://$KB_BUCKET/openfoodfacts/" --recursive --human-readable | tail -3 | awk '{print "  " $1 " " $2 " " $3 " " $4}'

echo -e "\nLast 3 Supermarket files:"
aws s3 ls "s3://$KB_BUCKET/supermarket-es/" --recursive --human-readable | tail -3 | awk '{print "  " $1 " " $2 " " $3 " " $4}'

# Overall status
echo -e "\n${YELLOW}Overall Status:${NC}"

OFF_STATE=$(echo "$OFF_STATUS" | jq -r '.State')
SUPER_STATE=$(echo "$SUPER_STATUS" | jq -r '.State')

if [ "$OFF_STATE" = "SUCCEEDED" ] && [ "$SUPER_STATE" = "SUCCEEDED" ] && [ "$DATA_COUNT" -gt 0 ] && [ "$KB_COUNT" -gt 0 ]; then
    echo -e "${GREEN}All systems operational - ETL pipeline healthy${NC}"
else
    echo -e "${RED}Issues detected - check job logs${NC}"
fi

echo "==============================="