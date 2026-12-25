class SaveFilePartRequest:
    def __init__(self, file_id, file_part, bytes): self.file_id = file_id; self.file_part = file_part; self.bytes = bytes
class SaveBigFilePartRequest:
    def __init__(self, file_id, file_part, file_total_parts, bytes): self.file_id = file_id; self.file_part = file_part; self.file_total_parts = file_total_parts; self.bytes = bytes
