import pandas as pd
from openai import OpenAI

from mindsdb.integrations.libs.base import BaseMLEngine
from mindsdb.integrations.libs.llm.utils import get_completed_prompts
from mindsdb.integrations.utilities.handler_utils import get_api_key

ENDPOINTS = {"global": "https://api.minimax.io/v1", "cn": "https://api.minimaxi.com/v1"}
DEFAULT_MODEL = "MiniMax-M4"


def endpoint(connection_args):
    region = connection_args.get("region", "global")
    if region not in ENDPOINTS:
        raise ValueError("MiniMax region must be 'global' or 'cn'")
    return ENDPOINTS[region]


class MiniMaxHandler(BaseMLEngine):
    name = "minimax"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.generative = True

    def create_engine(self, connection_args):
        base_url = endpoint(connection_args)
        key = get_api_key(self.name, connection_args, strict=False)
        if key:
            with OpenAI(api_key=key, base_url=base_url) as client:
                client.models.list()

    @staticmethod
    def create_validation(target, args=None, **kwargs):
        using = (args or {}).get("using", {})
        if bool(using.get("prompt_template")) == bool(using.get("question_column")):
            raise ValueError("Specify exactly one of prompt_template or question_column for MiniMax.")
        if "max_tokens" in using and (type(using["max_tokens"]) is not int or using["max_tokens"] < 1):
            raise ValueError("max_tokens must be a positive integer.")

    def create(self, target, args=None, **kwargs):
        self.create_validation(target, args)
        using = args["using"]
        self.model_storage.json_set(
            "args", {**using, "model_name": using.get("model_name") or DEFAULT_MODEL, "target": target}
        )

    def predict(self, df, args=None):
        settings = self.model_storage.json_get("args")
        if settings.get("prompt_template"):
            prompts, missing = get_completed_prompts(settings["prompt_template"], df.copy())
            missing = set(missing)
        else:
            questions = df[settings["question_column"]]
            prompts = questions.astype(str).tolist()
            missing = set(questions.isna().to_numpy().nonzero()[0])

        key = get_api_key(self.name, settings, self.engine_storage)
        base_url = endpoint(self.engine_storage.get_connection_args())
        options = {}
        if "max_tokens" in settings:
            options["max_completion_tokens"] = settings["max_tokens"]
        output = []
        with OpenAI(api_key=key, base_url=base_url) as client:
            for index, prompt in enumerate(prompts):
                if index in missing:
                    output.append(None)
                    continue
                response = client.chat.completions.create(
                    model=settings["model_name"], messages=[{"role": "user", "content": prompt}], **options
                )
                output.append(response.choices[0].message.content)
        return pd.DataFrame({settings["target"]: output})
