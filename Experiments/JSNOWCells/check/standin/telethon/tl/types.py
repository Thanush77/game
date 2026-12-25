class InputFile:
    def __init__(self, id, parts, name, md5_checksum): self.id = id; self.parts = parts; self.name = name; self.md5_checksum = md5_checksum
class InputFileBig:
    def __init__(self, id, parts, name): self.id = id; self.parts = parts; self.name = name
class DocumentAttributeFilename:
    def __init__(self, file_name): self.file_name = file_name
class InputMessagesFilterDocument: pass
