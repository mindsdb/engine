from mindsdb.integrations.libs.const import HANDLER_TYPE

from .creation_args import creation_args

try:
    from .minimax_handler import MiniMaxHandler as Handler

    import_error = None
except ImportError as error:
    Handler = None
    import_error = error

name = "minimax"
title = "MiniMax"
type = HANDLER_TYPE.ML
version = "0.1.0"
description = "Run MiniMax text models from SQL."
icon_path = "icon.svg"
permanent = False

model_using_args = {"minimax_api_key": {"secret": True}}

__all__ = ["Handler", "creation_args", "model_using_args"]
