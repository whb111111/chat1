"""Configuration for task management and automatic shopping workflow."""

import os
from typing import Dict, Any


# Task Management Configuration
TASK_CONFIG = {
    "max_concurrent_tasks": int(os.getenv("TASK_MAX_CONCURRENT", "10")),
    "task_timeout_seconds": int(os.getenv("TASK_TIMEOUT_SECONDS", "300")),
    "retry_attempts": int(os.getenv("TASK_RETRY_ATTEMPTS", "3")),
    "auto_task_planning": os.getenv("TASK_AUTO_PLANNING", "true").lower() == "true",
    "worker_sleep_interval": float(os.getenv("TASK_WORKER_SLEEP", "0.1")),
    "error_sleep_interval": float(os.getenv("TASK_ERROR_SLEEP", "1.0"))
}

# Shopping Integration Configuration
SHOPPING_CONFIG = {
    "auto_decision_enabled": os.getenv("SHOPPING_AUTO_DECISION", "true").lower() == "true",
    "auto_order_enabled": os.getenv("SHOPPING_AUTO_ORDER", "true").lower() == "true",
    "decision_confidence_threshold": float(os.getenv("SHOPPING_CONFIDENCE_THRESHOLD", "0.7")),
    "max_products_for_decision": int(os.getenv("SHOPPING_MAX_PRODUCTS", "10"))
}

# Logging Configuration for Task Management
TASK_LOGGING_CONFIG = {
    "log_level": os.getenv("TASK_LOG_LEVEL", "INFO"),
    "log_task_details": os.getenv("TASK_LOG_DETAILS", "true").lower() == "true",
    "log_execution_times": os.getenv("TASK_LOG_EXECUTION_TIMES", "true").lower() == "true"
}


def get_config(config_name: str) -> Dict[str, Any]:
    """Get configuration by name."""
    configs = {
        "task": TASK_CONFIG,
        "shopping": SHOPPING_CONFIG,
        "logging": TASK_LOGGING_CONFIG
    }
    return configs.get(config_name, {})


def is_feature_enabled(feature: str) -> bool:
    """Check if a specific feature is enabled."""
    feature_flags = {
        "task_management": TASK_CONFIG.get("auto_task_planning", True),
        "auto_decision": SHOPPING_CONFIG.get("auto_decision_enabled", True),
        "auto_order": SHOPPING_CONFIG.get("auto_order_enabled", True)
    }
    return feature_flags.get(feature, False)
