"""EA integration adapters for the diffeq-forex-stack."""
from .ea_bridge import EABridge, get_ea_signal, get_ea_indicator_signal, STACK_ROOT, PROJECT_ROOT

__all__ = ["EABridge", "get_ea_signal", "get_ea_indicator_signal", "STACK_ROOT", "PROJECT_ROOT"]
