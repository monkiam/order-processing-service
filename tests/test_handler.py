"""Unit tests for order processing handler."""
import json
import pytest
from unittest.mock import patch, MagicMock

import sys
sys.path.insert(0, 'src')
from handler import handler, validate_order


class TestValidateOrder:
    def test_valid_order(self):
        is_valid, msg = validate_order({'product': 'widget', 'quantity': 5})
        assert is_valid is True
        assert msg == ""

    def test_missing_product(self):
        is_valid, msg = validate_order({'quantity': 1})
        assert is_valid is False
        assert "product" in msg

    def test_invalid_quantity_zero(self):
        is_valid, msg = validate_order({'product': 'widget', 'quantity': 0})
        assert is_valid is False
        assert "Quantity" in msg

    def test_invalid_quantity_over_limit(self):
        is_valid, msg = validate_order({'product': 'widget', 'quantity': 101})
        assert is_valid is False
        assert "Quantity" in msg

    def test_invalid_email(self):
        is_valid, msg = validate_order({'product': 'widget', 'email': 'notanemail'})
        assert is_valid is False
        assert "email" in msg

    def test_valid_order_with_email(self):
        is_valid, msg = validate_order({
            'product': 'widget',
            'quantity': 3,
            'email': 'user@example.com'
        })
        assert is_valid is True


class TestHandler:
    @patch('handler.table')
    def test_successful_order(self, mock_table):
        mock_table.put_item.return_value = {}
        context = MagicMock()
        context.aws_request_id = 'test-123'
        context.function_version = '$LATEST'

        event = {
            'body': json.dumps({'product': 'widget', 'quantity': 2})
        }

        response = handler(event, context)
        assert response['statusCode'] == 201
        body = json.loads(response['body'])
        assert 'orderId' in body
        assert body['status'] == 'pending'

    def test_invalid_json(self):
        context = MagicMock()
        context.aws_request_id = 'test-123'
        context.function_version = '$LATEST'

        event = {'body': 'not valid json{{{'}
        response = handler(event, context)
        assert response['statusCode'] == 400

    @patch('handler.table')
    def test_missing_product(self, mock_table):
        context = MagicMock()
        context.aws_request_id = 'test-123'
        context.function_version = '$LATEST'

        event = {'body': json.dumps({'quantity': 1})}
        response = handler(event, context)
        assert response['statusCode'] == 400
