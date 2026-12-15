"""
DRF Serializers for AML models
"""
from rest_framework import serializers
from .rules.network_thresholds import NETWORK_THRESHOLD_KEYS, valid_network_threshold
from .models import Customer, Transaction, Alert, AlertComment, RiskScore, Rule, Report, ReportComment, AuditLog, Device, Merchant, WatchlistEntry


class CustomerSerializer(serializers.ModelSerializer):
    """Serializer for Customer model"""
    
    class Meta:
        model = Customer
        fields = [
            'id', 'customer_id', 'first_name', 'last_name', 'email', 'phone',
            'customer_type', 'date_of_birth', 'national_id', 'address',
            'city', 'province', 'country', 'registration_date', 'is_active',
            'current_risk_level', 'risk_score', 'is_pep',
            'last_reviewed_at', 'next_review_due', 'review_notes',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'last_reviewed_at', 'next_review_due', 'review_notes']


class DeviceSerializer(serializers.ModelSerializer):
    """Serializer for Device model (fraud/abuse device fingerprinting)"""

    class Meta:
        model = Device
        fields = [
            'id', 'device_id', 'fingerprint_hash', 'device_type', 'os',
            'browser', 'ip_address', 'is_emulator', 'is_rooted',
            'first_seen_at', 'last_seen_at'
        ]
        read_only_fields = ['id', 'first_seen_at', 'last_seen_at']


class MerchantSerializer(serializers.ModelSerializer):
    """Serializer for Merchant model (fraud/abuse merchant risk)"""

    class Meta:
        model = Merchant
        fields = [
            'id', 'merchant_id', 'name', 'category', 'risk_score',
            'chargeback_rate', 'refund_rate', 'is_active',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']


class TransactionSerializer(serializers.ModelSerializer):
    """Serializer for Transaction model"""
    customer_detail = CustomerSerializer(source='customer', read_only=True)
    device_detail = DeviceSerializer(source='device', read_only=True)
    merchant_detail = MerchantSerializer(source='merchant', read_only=True)

    class Meta:
        model = Transaction
        fields = [
            'id', 'transaction_id', 'customer', 'customer_detail',
            'transaction_type', 'amount', 'currency', 'status',
            'sender_account', 'receiver_account', 'receiver_name',
            'receiver_country', 'device', 'device_detail', 'merchant',
            'merchant_detail', 'description', 'transaction_date',
            'risk_score', 'is_suspicious', 'flagged_reasons',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'risk_score', 'is_suspicious',
                           'flagged_reasons', 'created_at', 'updated_at']


class RuleSerializer(serializers.ModelSerializer):
    """Serializer for Rule model"""

    def validate(self, attrs):
        rule_type = attrs.get('rule_type', getattr(self.instance, 'rule_type', None))
        config = attrs.get('configuration', getattr(self.instance, 'configuration', None))
        if isinstance(config, dict):
            for key in sorted(NETWORK_THRESHOLD_KEYS.intersection(config)):
                if rule_type != 'THRESHOLD' or not valid_network_threshold(config[key]):
                    raise serializers.ValidationError({'configuration': f'{key} requires a THRESHOLD rule and an integer from 1 to 1000000000.'})
        return attrs

    class Meta:
        model = Rule
        fields = [
            'id', 'name', 'description', 'rule_type', 'status',
            'configuration', 'priority', 'risk_weight',
            'created_by', 'created_at', 'updated_at', 'last_applied_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'last_applied_at']


class AlertSerializer(serializers.ModelSerializer):
    """Serializer for Alert model"""
    transaction_detail = TransactionSerializer(source='transaction', read_only=True)
    customer_detail = CustomerSerializer(source='customer', read_only=True)
    triggered_rules_detail = RuleSerializer(source='triggered_rules', many=True, read_only=True)
    
    class Meta:
        model = Alert
        fields = [
            'id', 'alert_id', 'transaction', 'transaction_detail',
            'customer', 'customer_detail', 'severity', 'status',
            'title', 'description', 'triggered_rules', 'triggered_rules_detail',
            'risk_score', 'explanation', 'reviewed_by', 'reviewed_at', 'review_notes',
            'resolution_notes', 'assigned_to', 'assigned_at', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'alert_id', 'assigned_at', 'created_at', 'updated_at']


class AlertCommentSerializer(serializers.ModelSerializer):
    """Serializer for AlertComment — alert investigation/case history thread"""

    class Meta:
        model = AlertComment
        fields = ['id', 'alert', 'comment_type', 'comment', 'author', 'created_at']
        read_only_fields = ['id', 'alert', 'comment_type', 'author', 'created_at']


class RiskScoreSerializer(serializers.ModelSerializer):
    """Serializer for RiskScore model"""
    customer_detail = CustomerSerializer(source='customer', read_only=True)
    
    class Meta:
        model = RiskScore
        fields = [
            'id', 'customer', 'customer_detail', 'transaction',
            'score_type', 'score', 'factors', 'calculation_method',
            'calculated_at', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']


class ReportSerializer(serializers.ModelSerializer):
    """Serializer for Report model"""
    
    class Meta:
        model = Report
        fields = [
            'id', 'report_id', 'report_type', 'status', 'title', 'description',
            'report_data', 'related_alerts', 'related_transactions',
            'related_customers', 'file_path', 'file_format',
            'submitted_by', 'submitted_at', 'regulatory_body',
            'period_start', 'period_end', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'report_id', 'created_at', 'updated_at']


class ReportCommentSerializer(serializers.ModelSerializer):
    """Serializer for ReportComment — report workflow history thread."""

    class Meta:
        model = ReportComment
        fields = ['id', 'report', 'comment_type', 'previous_status', 'new_status', 'comment', 'author', 'created_at']
        read_only_fields = fields


class AuditLogSerializer(serializers.ModelSerializer):
    """Read-only serializer for audit log (compliance API)."""
    class Meta:
        model = AuditLog
        fields = [
            'id', 'timestamp', 'method', 'path', 'user', 'ip_address',
            'status_code', 'user_agent', 'request_body'
        ]
        read_only_fields = fields


class MonitorTransactionSerializer(serializers.Serializer):
    """Serializer for transaction monitoring endpoint"""
    transaction_id = serializers.CharField(required=True)
    asynchronous = serializers.BooleanField(default=False)


class ReviewAlertSerializer(serializers.Serializer):
    """Serializer for alert review endpoint"""
    status = serializers.ChoiceField(
        choices=['RESOLVED', 'FALSE_POSITIVE', 'ESCALATED', 'UNDER_REVIEW'],
        required=True
    )
    notes = serializers.CharField(required=True, allow_blank=True)


class AssignAlertSerializer(serializers.Serializer):
    """Serializer for alert assignment endpoint (Issue #39: case management)"""
    assigned_to = serializers.CharField(required=True, allow_blank=True, max_length=100)
    notes = serializers.CharField(required=False, allow_blank=True, default='')


class BulkAssignAlertsSerializer(serializers.Serializer):
    """Bulk assignment of alerts (Issue #42)"""
    alert_ids = serializers.ListField(
        child=serializers.CharField(max_length=100), allow_empty=False, max_length=500
    )
    assigned_to = serializers.CharField(required=True, allow_blank=True, max_length=100)
    notes = serializers.CharField(required=False, allow_blank=True, default='')


class BulkReviewAlertsSerializer(serializers.Serializer):
    """Bulk review of alerts (Issue #42)"""
    alert_ids = serializers.ListField(
        child=serializers.CharField(max_length=100), allow_empty=False, max_length=500
    )
    status = serializers.ChoiceField(
        choices=['RESOLVED', 'FALSE_POSITIVE', 'ESCALATED', 'UNDER_REVIEW']
    )
    notes = serializers.CharField(required=True, allow_blank=True)


class WatchlistEntrySerializer(serializers.ModelSerializer):
    """Serializer for WatchlistEntry (Issue #40)"""

    class Meta:
        model = WatchlistEntry
        fields = [
            'id', 'entry_type', 'country_code', 'name', 'national_id',
            'source_list', 'notes', 'is_active', 'added_by',
            'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'added_by', 'created_at', 'updated_at']

    def validate(self, attrs):
        from django.core.exceptions import ValidationError as DjangoValidationError
        data = {}
        if self.instance:
            data = {f: getattr(self.instance, f) for f in
                    ('entry_type', 'country_code', 'name', 'national_id')}
        data.update(attrs)
        instance = WatchlistEntry(**data)
        try:
            instance.clean()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.message_dict if hasattr(exc, 'error_dict') else exc.messages)
        for field in ('country_code', 'name', 'national_id'):
            if field in attrs or self.instance is None:
                attrs[field] = getattr(instance, field)
        return attrs


class GenerateReportSerializer(serializers.Serializer):
    """Serializer for report generation endpoint"""
    report_type = serializers.ChoiceField(
        choices=['SAR', 'CTR', 'CUSTOM'],
        required=True
    )
    period_start = serializers.DateTimeField(required=True)
    period_end = serializers.DateTimeField(required=True)
    format = serializers.ChoiceField(
        choices=['JSON', 'CSV', 'PDF'],
        default='JSON'
    )
    threshold = serializers.DecimalField(
        max_digits=15, 
        decimal_places=2, 
        required=False,
        help_text="Required for CTR reports"
    )

