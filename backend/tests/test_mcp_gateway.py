import pytest

from app.services.mcp_gateway import validate_mcp_url


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/mcp",
        "http://10.0.0.8/mcp",
        "http://169.254.169.254/mcp",
        "http://localhost/mcp",
    ],
)
def test_mcp_rejects_private_targets_by_default(url):
    with pytest.raises(ValueError, match="private"):
        validate_mcp_url(url, allow_private=False)
