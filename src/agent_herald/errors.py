class NotifyError(Exception):
    """可预期的失败。code 供程序判断，message 供人阅读。"""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
