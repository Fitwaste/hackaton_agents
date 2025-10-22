# 🧪 Lambda Console Test Events

## 📋 Overview
These are test events you can use in the AWS Lambda Console to test your `grocery-shopper-agent-api` function directly.

## 🔧 How to Use in AWS Console

1. **Go to AWS Lambda Console** → Functions → `grocery-shopper-agent-api`
2. **Click "Test"** tab
3. **Create new test event** or select existing one
4. **Copy and paste** the JSON from the files below
5. **Click "Test"** to execute

## 📁 Test Events Available

### 1. Health Check (`health_check_event.json`)
Tests the health endpoint - should return agent status.

**Expected Response:**
```json
{
  "statusCode": 200,
  "headers": {...},
  "body": "{\"status\": \"healthy\", \"agent_id\": \"BEXGDH6ITA\"}"
}
```

### 2. Grocery Search (`grocery_search_event.json`)
Tests product search functionality with a typical query.

**Expected Response:**
```json
{
  "statusCode": 200,
  "headers": {...},
  "body": "{\"query\": \"Find organic tomatoes under 3 euros\", \"session_id\": \"test-console-session\", \"response\": \"[Agent response here]\", \"agent_id\": \"BEXGDH6ITA\"}"
}
```

### 3. Grocery Chat (`grocery_chat_event.json`)
Tests conversational chat functionality in Spanish.

**Expected Response:**
```json
{
  "statusCode": 200,
  "headers": {...},
  "body": "{\"message\": \"¿Qué productos de pollo me recomiendas?\", \"session_id\": \"test-chat-session\", \"response\": \"[Agent response here]\", \"agent_id\": \"BEXGDH6ITA\"}"
}
```

### 4. Error Handling (`error_handling_event.json`)
Tests error handling with invalid payload.

**Expected Response:**
```json
{
  "statusCode": 400,
  "headers": {...},
  "body": "{\"error\": \"Query parameter is required\"}"
}
```

## 🔍 Understanding the Event Structure

### Key Fields Explained:

```json
{
  "version": "2.0",                    // API Gateway v2 format
  "routeKey": "POST /grocery/search",  // Route being tested
  "rawPath": "/grocery/search",        // URL path
  "requestContext": {
    "http": {
      "method": "POST",                // HTTP method
      "path": "/grocery/search"        // Path again
    }
  },
  "body": "{...json payload...}",      // Request body (JSON as string)
  "isBase64Encoded": false            // Body encoding
}
```

## 🐛 Debugging Tips

### If Tests Fail:

1. **Check CloudWatch Logs**:
   - Go to CloudWatch → Log groups → `/aws/lambda/grocery-shopper-agent-api`
   - Look for error messages and stack traces

2. **Common Issues**:
   - **Agent not found**: Verify `BEXGDH6ITA` exists and is prepared
   - **Permission errors**: Check IAM role has Bedrock permissions
   - **Throttling**: Wait between tests to avoid rate limits
   - **JSON format**: Ensure `body` field is valid JSON string

3. **Test Incrementally**:
   - Start with health check
   - Then try grocery search
   - Finally test chat and error handling

## 📊 Expected Performance

- **Health Check**: ~50-200ms
- **Grocery Search**: ~2-10 seconds (depends on agent processing)
- **Chat**: ~2-10 seconds (depends on agent processing)
- **Error Handling**: ~50-200ms

## 🔄 Modifying Test Events

To test different queries, modify the `body` field:

```json
"body": "{\"query\": \"YOUR CUSTOM QUERY HERE\", \"session_id\": \"your-session-id\"}"
```

Remember: The `body` must be a JSON string (escaped quotes), not a JSON object.

---

## 🎯 Quick Test Steps

1. **Start with Health Check** - Should always work
2. **Try Grocery Search** - Test core functionality  
3. **Test Error Handling** - Verify validation works
4. **Try Chat** - Test conversational flow

If all tests pass, your Lambda function is working correctly! 🎉