from collections import OrderedDict

from mindsdb.integrations.libs.const import HANDLER_CONNECTION_ARG_TYPE as ARG_TYPE

creation_args = OrderedDict(
    minimax_api_key={"type": ARG_TYPE.STR, "label": "MiniMax API key", "required": False, "secret": True},
    region={"type": ARG_TYPE.STR, "label": "MiniMax region (global or cn)", "required": False},
)
