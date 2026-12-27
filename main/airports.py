class Airport:
    '''
    Airport code and full name for SQL and the website.
    '''
    def __init__(self, code, name):
        self.code = code
        self.name = name

    @property
    def folder(self):
        return self.code.lower()

AIRPORTS = (
    Airport("KSAN", "San Diego"),
    Airport("KLAX", "Los Angeles")
    )