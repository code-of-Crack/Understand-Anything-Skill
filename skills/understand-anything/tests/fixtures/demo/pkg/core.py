from .util import slugify


class Greeter:
    def __init__(self, name: str) -> None:
        self.name = name

    def greet(self) -> str:
        return f"hello {slugify(self.name)}"


def run(name: str) -> str:
    return Greeter(name).greet()
