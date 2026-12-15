class AnswerFilter:
    """Remove Qwen reasoning blocks, including tags split across stream chunks."""
    def __init__(self):
        self.buffer = ""
        self.thinking = False

    def feed(self, chunk):
        self.buffer += chunk
        output = []
        while self.buffer:
            tag = "</think>" if self.thinking else "<think>"
            pos = self.buffer.find(tag)
            if pos >= 0:
                if not self.thinking:
                    output.append(self.buffer[:pos])
                self.buffer = self.buffer[pos+len(tag):]
                self.thinking = not self.thinking
                continue
            keep = max((i for i in range(1,len(tag)) if self.buffer.endswith(tag[:i])), default=0)
            end = len(self.buffer)-keep
            if not self.thinking:
                output.append(self.buffer[:end])
            self.buffer = self.buffer[end:]
            break
        return "".join(output)

    def finish(self):
        # Never emit incomplete reasoning tags or an unfinished thinking block.
        self.buffer = ""
        return ""

def public_answer(text):
    f = AnswerFilter()
    return f.feed(text)+f.finish()
