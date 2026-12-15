"""Configuration shared by live rule evaluation and simulation."""

NETWORK_THRESHOLD_KEYS = frozenset({
    'device_customer_count_threshold',
    'customer_merchant_count_threshold',
})


def valid_network_threshold(value):
    return type(value) is int and 1 <= value <= 1_000_000_000
