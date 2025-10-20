#!/bin/bash

# =============================================================================
# Sync ETL Scripts to S3
# Sube scripts ETL locales a S3 y actualiza los jobs de Glue
# =============================================================================

set -e

REGION="eu-west-3"
SCRIPTS_BUCKET="grocery-shopper-data-glue-scripts-dev-033995042753"
SCRIPTS_DIR="/home/acraf/startup/hackaton_agents/services/grocery_shopper/data/etl/glue-scripts"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}📤 Syncing ETL Scripts to S3${NC}"
echo "================================"

# Check if scripts directory exists
if [ ! -d "$SCRIPTS_DIR" ]; then
    echo -e "${RED}❌ Scripts directory not found: $SCRIPTS_DIR${NC}"
    exit 1
fi

# Upload scripts to S3
echo -e "${YELLOW}⬆️  Uploading scripts...${NC}"

cd "$SCRIPTS_DIR"

for script in *.py; do
    if [ -f "$script" ]; then
        echo "Uploading $script..."
        aws s3 cp "$script" "s3://$SCRIPTS_BUCKET/scripts/" --region "$REGION"
        
        if [ $? -eq 0 ]; then
            echo -e "${GREEN}✅ Uploaded: $script${NC}"
        else
            echo -e "${RED}❌ Failed to upload: $script${NC}"
            exit 1
        fi
    fi
done

# List uploaded scripts
echo -e "\n${YELLOW}📋 Scripts in S3:${NC}"
aws s3 ls "s3://$SCRIPTS_BUCKET/scripts/" --human-readable --region "$REGION"

# Show job configurations
echo -e "\n${BLUE}🔧 Current Glue Job Configurations:${NC}"

JOBS=("grocery-shopper-openfoodfacts-etl-dev" "grocery-shopper-supermarket-es-etl-dev")

for job in "${JOBS[@]}"; do
    echo -e "\n${YELLOW}Job: $job${NC}"
    aws glue get-job \
        --job-name "$job" \
        --region "$REGION" \
        --query 'Job.{Name:Name,ScriptLocation:Command.ScriptLocation,LastModified:LastModifiedOn}' \
        --output table
done

echo -e "\n${GREEN}✅ Script sync completed!${NC}"
echo -e "\n${BLUE}📋 Next steps:${NC}"
echo "1. Run ETL pipeline: ./run_etl_pipeline.sh"
echo "2. Monitor jobs: ./monitor_etl_jobs.sh"
echo "3. If you updated scripts, consider updating job definitions if needed"