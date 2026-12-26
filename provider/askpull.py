from typing import Any

from dify_plugin import ToolProvider
from dify_plugin.errors.tool import ToolProviderCredentialValidationError

from tools.common import connect


class AskPullProvider(ToolProvider):
    def _validate_credentials(self, credentials: dict[str, Any]) -> None:
        # Reads the balance, which is free.
        try:
            connect(credentials).request("GET", "/v1/me")
        except Exception as e:
            raise ToolProviderCredentialValidationError(str(e)) from e
