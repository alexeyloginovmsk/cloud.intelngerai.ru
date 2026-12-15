from services.ai.response_filter import AnswerFilter, public_answer

def test_full_reasoning_block():
    assert public_answer("<think>hidden</think>Hello") == "Hello"

def test_split_tags():
    f=AnswerFilter()
    parts=["<th","ink>secret","</thi","nk>","Привет","!"]
    assert "".join(f.feed(x) for x in parts)+f.finish()=="Привет!"

def test_unfinished_reasoning():
    assert public_answer("<think>hidden")==""

def test_normal_answer():
    assert public_answer("Привет! Чем помочь?")=="Привет! Чем помочь?"
