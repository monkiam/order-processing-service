"""
Order Processing Service - Lambda Handler
Processes incoming orders via API Gateway, validates input,
and stores orders in DynamoDB.
"""
import json
import os
import uuid
import logging
from datetime import datetime, timezone

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

# Configure structured logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Configure boto3 with retries
boto_config = Config(
    retries={'max_attempts': 3, 'mode': 'adaptive'},
    connect_timeout=5,
    read_timeout=10
)

dynamodb = boto3.resource('dynamodb', config=boto_config)
table = dynamodb.Table(os.environ.get('TABLE_NAME', 'orders'))


def validate_order(body: dict) -> tuple[bool, str]:
    """Validate order payload.

    Args:
        body: Parsed request body

    Returns:
        Tuple of (is_valid, error_message)
    """
    if not body.get('product'):
        return False, "Missing required field: product"

    quantity = body.get('quantity', 1)
    if not isinstance(quantity, int) or quantity < 1 or quantity > 100:
        return False, "Quantity must be an integer between 1 and 100"

    if body.get('email') and '@' not in body['email']:
        return False, "Invalid email format"

    return True, ""


def handler(event, context):
    """Process incoming order requests.

    Accepts POST requests with order details, validates the input,
    generates an order ID, and stores the order in DynamoDB.

    Args:
        event: API Gateway proxy event
        context: Lambda context

    Returns:
        API Gateway proxy response
    """
    logger.info("Processing order request", extra={
        'request_id': context.aws_request_id,
        'function_version': context.function_version
    })

    try:
        # Parse request body
        body = json.loads(event.get('body', '{}')) if event.get('body') else {}
    except json.JSONDecodeError:
        logger.warning("Invalid JSON in request body")
        return _response(400, {'error': 'Invalid JSON in request body'})

    # Validate input
    is_valid, error_msg = validate_order(body)
    if not is_valid:
        logger.warning(f"Validation failed: {error_msg}")
        return _response(400, {'error': error_msg})

    # Create order
    order_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    item = {
        'orderId': order_id,
        'product': body['product'],
        'quantity': body.get('quantity', 1),
        'email': body.get('email', ''),
        'status': 'pending',
        'createdAt': now,
        'updatedAt': now
    }

    try:
        table.put_item(Item=item)
        logger.info(f"Order created successfully: {order_id}")
    except ClientError as e:
        logger.error(f"DynamoDB error: {e.response['Error']['Message']}")
        return _response(503, {'error': 'Service temporarily unavailable'})

    return _response(201, {
        'orderId': order_id,
        'status': 'pending',
        'createdAt': now
    })


def _response(status_code: int, body: dict) -> dict:
    """Build API Gateway proxy response."""
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'X-Request-Id': str(uuid.uuid4())
        },
        'body': json.dumps(body)
    }
