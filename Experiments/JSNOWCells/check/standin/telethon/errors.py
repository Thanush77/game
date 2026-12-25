class RPCError(Exception):
    def __init__(self, code, message): super().__init__(f'RPCError {code}: {message}'); self.code = code; self.message = message


class FloodWaitError(RPCError):
    def __init__(self, seconds): super().__init__(420, f'A wait of {seconds} seconds is required'); self.seconds = seconds
