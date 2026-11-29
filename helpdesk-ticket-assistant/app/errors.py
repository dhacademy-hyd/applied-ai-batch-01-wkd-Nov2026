class ProviderFailure(Exception):
    status_code = 502
    code = "provider_failure"
    message = "The AI provider failed or returned an invalid response. Try again later."


class ProviderTimeout(ProviderFailure):
    status_code = 504
    code = "provider_timeout"
    message = "The AI provider timed out. Try again later."
