#!/bin/bash

# =============================================================================
# ETL Pipeline Execution Script
# Ejecuta los jobs de AWS Glue existentes para ingestar datos
# =============================================================================

set -e

# Configuration
REGION="eu-west-3"
ENVIRONMENT="dev"

# Job names (existing jobs in AWS Glue)
OPENFOODFACTS_JOB="grocery-shopper-openfoodfacts-etl-dev"
SUPERMARKET_JOB="grocery-shopper-supermarket-es-etl-dev"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}Grocery Shopper ETL Pipeline${NC}"
echo "====================================="
echo "Region: $REGION"
echo "Environment: $ENVIRONMENT"
echo "====================================="

# Function to start a Glue job
start_job() {
    local job_name=$1
    local job_description=$2
    
    echo -e "\n${YELLOW}Starting $job_description...${NC}" >&2
    
    local run_id=$(aws glue start-job-run \
        --job-name "$job_name" \
        --region "$REGION" \
        --query 'JobRunId' \
        --output text)
    
    if [ $? -eq 0 ]; then
        echo -e "${GREEN}Job started: $run_id${NC}" >&2
        echo "$run_id"
    else
        echo -e "${RED}Failed to start $job_name${NC}" >&2
        exit 1
    fi
}

# Function to check job status
check_job_status() {
    local job_name=$1
    local run_id=$2
    
    aws glue get-job-run \
        --job-name "$job_name" \
        --run-id "$run_id" \
        --region "$REGION" \
        --query 'JobRun.JobRunState' \
        --output text
}

# Function to get job error details
get_job_error() {
    local job_name=$1
    local run_id=$2
    
    aws glue get-job-run \
        --job-name "$job_name" \
        --run-id "$run_id" \
        --region "$REGION" \
        --query 'JobRun.ErrorMessage' \
        --output text
}

# Start ETL jobs
echo -e "\n${YELLOW}Starting ETL Jobs...${NC}"

OPENFOODFACTS_RUN=$(start_job "$OPENFOODFACTS_JOB" "OpenFoodFacts ETL")
SUPERMARKET_RUN=$(start_job "$SUPERMARKET_JOB" "Spanish Supermarket ETL")

echo -e "\n${YELLOW}Monitoring job execution...${NC}"

# Monitor jobs
TIMEOUT=1800  # 30 minutes
ELAPSED=0
CHECK_INTERVAL=30

while [ $ELAPSED -lt $TIMEOUT ]; do
    OPENFOODFACTS_STATUS=$(check_job_status "$OPENFOODFACTS_JOB" "$OPENFOODFACTS_RUN")
    SUPERMARKET_STATUS=$(check_job_status "$SUPERMARKET_JOB" "$SUPERMARKET_RUN")
    
    echo "Status: OpenFoodFacts=$OPENFOODFACTS_STATUS, Supermarket=$SUPERMARKET_STATUS"
    
    # Check if both jobs completed successfully
    if [ "$OPENFOODFACTS_STATUS" = "SUCCEEDED" ] && [ "$SUPERMARKET_STATUS" = "SUCCEEDED" ]; then
        echo -e "${GREEN}All ETL jobs completed successfully!${NC}"
        break
    fi
    
    # Check if any job failed
    if [ "$OPENFOODFACTS_STATUS" = "FAILED" ] || [ "$SUPERMARKET_STATUS" = "FAILED" ]; then
        echo -e "${RED}ETL jobs failed${NC}"
        
        if [ "$OPENFOODFACTS_STATUS" = "FAILED" ]; then
            echo "OpenFoodFacts error:"
            get_job_error "$OPENFOODFACTS_JOB" "$OPENFOODFACTS_RUN"
        fi
        
        if [ "$SUPERMARKET_STATUS" = "FAILED" ]; then
            echo "Supermarket error:" 
            get_job_error "$SUPERMARKET_JOB" "$SUPERMARKET_RUN"
        fi
        
        exit 1
    fi
    
    sleep $CHECK_INTERVAL
    ELAPSED=$((ELAPSED + CHECK_INTERVAL))
done

if [ $ELAPSED -ge $TIMEOUT ]; then
    echo -e "${RED}Jobs timed out after ${TIMEOUT}s${NC}"
    exit 1
fi

# Verify S3 output
echo -e "\n${YELLOW}Verifying S3 output...${NC}"

DATA_BUCKET="grocery-shopper-data-dev-033995042753"
KB_BUCKET="grocery-shopper-data-kb-dev-033995042753"

# Check data files
DATA_FILES=$(aws s3 ls "s3://$DATA_BUCKET/" --recursive | wc -l)
KB_FILES=$(aws s3 ls "s3://$KB_BUCKET/" --recursive | wc -l)

echo "  Data files: $DATA_FILES"
echo "  KB files: $KB_FILES"

if [ "$DATA_FILES" -gt 0 ] && [ "$KB_FILES" -gt 0 ]; then
    echo -e "${GREEN}S3 data populated successfully${NC}"
else
    echo -e "${RED}S3 data population incomplete${NC}"
    exit 1
fi

# Show recent files
echo -e "\n${BLUE}Recent ETL outputs:${NC}"
echo "Data bucket:"
aws s3 ls "s3://$DATA_BUCKET/" --recursive --human-readable | tail -5

echo -e "\nKnowledge Base bucket:"
aws s3 ls "s3://$KB_BUCKET/" --recursive --human-readable | tail -5

echo -e "\n${GREEN}ETL Pipeline completed successfully!${NC}"
echo "====================================="
echo "Next steps:"
echo "1. Sync Knowledge Base with new data"
echo "2. Test Bedrock agent with updated data"
echo "3. Monitor data quality and completeness"