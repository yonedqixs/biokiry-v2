"""
Client configuration.
Change SERVER_URL to your deployed Render service URL.
"""

# Local example:
# SERVER_URL = "http://127.0.0.1:5000"
# Render example:
SERVER_URL = "https://kstubiokiry-e09l.onrender.com"

_session_user = None


def set_session(token_or_user=None, user_data=None):
    """
    Save current user snapshot.
    Backward compatible with old signature set_session(token, user_data).
    """
    global _session_user
    if user_data is not None:
        _session_user = user_data
    elif isinstance(token_or_user, dict):
        _session_user = token_or_user
    else:
        _session_user = None


def get_token():
    """JWT is no longer used; kept for compatibility."""
    return None


def get_current_user():
    """Get current session user snapshot."""
    return _session_user


def clear_session():
    """Clear local session snapshot."""
    global _session_user
    _session_user = None


def is_logged_in():
    """Check whether a user is currently stored in local session snapshot."""
    return _session_user is not None
