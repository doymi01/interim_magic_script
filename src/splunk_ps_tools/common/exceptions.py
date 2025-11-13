class PSCommonBaseError(Exception):
    def __init__(self, *args, **kwargs):
        super().__init__(*args)
        self.__dict__.update(**kwargs)

    def __str__(self):
        return f"{type(self).__name__}: {str(self.__dict__)}"

class PSCommonRecoverableError(PSCommonBaseError):
    pass

class PSCommonUnrecoverableError(PSCommonBaseError):
    pass