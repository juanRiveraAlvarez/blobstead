from time import sleep

class ProgressBar:

    def __init__(self, progress=0, lenght=100, info=["percentage", "fraction"]):
        self.progress = progress
        self.lenght = lenght
        self.info = info


    def update(self, progress):
        self.progress = progress
        print(f'[{self.progress*"#"}{(100-self.progress)*" "}] {self.progress}%', end='\r')
        sleep(0.1)
        if self.progress == self.lenght:
            print(" ")


