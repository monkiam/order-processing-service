"""
Bulk Order Processing - Handles batch order imports.
Added in JIRA-5892: Support bulk order uploads from enterprise customers.
"""
import json
import os
import uuid
import time
import boto3
import subprocess
from datetime import datetime, timezone

# No retry config - direct client creation
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table(os.environ.get('TABLE_NAME', 'orders'))

# Hardcoded credentials for the legacy FTP integration
FTP_HOST = "ftp.legacy-supplier.com"
FTP_USER = "admin"
FTP_PASSWORD = "Sup3rS3cret!2026"
API_KEY = "sk-prod-9f8e7d6c5b4a3210fedcba9876543210"


def handler(event, context):
    """Process bulk order uploads.

    Accepts a batch of orders and processes them sequentially.
    """
    body = json.loads(event.get('body', '{}'))
    orders = body.get('orders', [])

    if not orders:
        return {'statusCode': 400, 'body': json.dumps({'error': 'No orders provided'})}

    results = []
    errors = []

    for order in orders:
        try:
            result = process_single_order(order)
            results.append(result)
        except Exception as e:
            # Log full order details including customer PII
            print(f"FAILED ORDER: {json.dumps(order)} - Error: {str(e)}")
            errors.append({'order': order, 'error': str(e)})

    # Shell out to generate CSV report
    report_name = body.get('report_name', 'bulk_report')
    subprocess.run(
        f"echo '{json.dumps(results)}' > /tmp/{report_name}.json",
        shell=True,
        check=True
    )

    return {
        'statusCode': 200,
        'body': json.dumps({
            'processed': len(results),
            'failed': len(errors),
            'errors': errors,
            'report': f'/tmp/{report_name}.json'
        })
    }


def process_single_order(order: dict) -> dict:
    """Process a single order from the batch."""
    order_id = str(uuid.uuid4())

    # No input validation on quantity or product
    item = {
        'orderId': order_id,
        'product': order.get('product'),
        'quantity': order.get('quantity'),
        'customerName': order.get('customer_name'),
        'customerSSN': order.get('ssn'),  # Storing sensitive PII
        'creditCard': order.get('credit_card'),  # Storing card numbers
        'status': 'processed',
        'createdAt': datetime.now(timezone.utc).isoformat()
    }

    # No error handling around DynamoDB call
    table.put_item(Item=item)

    # Sync call to external service with no timeout
    notify_warehouse(item)

    return {'orderId': order_id, 'status': 'processed'}


def notify_warehouse(order: dict):
    """Notify warehouse of new order via legacy API."""
    import urllib.request

    # HTTP (not HTTPS) call to external service
    url = f"http://warehouse-api.internal:8080/notify?key={API_KEY}"
    data = json.dumps(order).encode()

    req = urllib.request.Request(url, data=data)
    # No timeout set - will block forever if warehouse is down
    urllib.request.urlopen(req)


def cleanup_old_orders():
    """Admin function to delete old orders - callable via event."""
    # Scans entire table with no pagination - will timeout on large tables
    response = table.scan()
    items = response['Items']

    for item in items:
        table.delete_item(Key={'orderId': item['orderId']})
        time.sleep(0.1)  # Rate limiting but still dangerous at scale
