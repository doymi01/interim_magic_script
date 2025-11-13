import re
from ...magic_script.exceptions import InvalidCronError, EmptyCronError

class Cron():

    re_every_x = re.compile(r'(\d+(?:-\d+)?|\*)(\/(\d+))')
    re_comma_list = re.compile(r'^(\d+(?:,\d+)+)$')
    re_valid_cron = re.compile(
        r'(?P<minute>[-\d\/,\*]+)\s+'
        r'(?P<hour>[-\d\/,\*]+)\s+'
        r'(?P<day>[-\d\/,\*]+)\s+'
        r'(?P<month>[-\d\/,\*]+)\s+'
        r'(?P<day_of_week>[-\d\/,\*]+)')
    
    re_simple_cron = re.compile(
        r'(?P<minute>(?P<m>(\*|\d+(?:-\d+)*(?:,\d+(?:-\d+)*)*))(?P<m_div>\/\d+)?)\s+'
        r'(?P<hour>(?P<h>(\*|\d+(?:-\d+)*(?:,\d+(?:-\d+)*)*))(?P<h_div>\/\d+)?)\s+'
        r'(?P<day>(?P<d>(\*|\d+(?:-\d+)*(?:,\d+(?:-\d+)*)*))(?P<d_div>\/\d+)?)\s+'
        r'(?P<month>(?P<mo>(\*|\d+(?:-\d+)*(?:,\d+(?:-\d+)*)*))(?P<mo_div>\/\d+)?)\s+'
        r'(?P<day_of_week>(?P<dw>(\*|\d+(?:-\d+)*(?:,\d+(?:-\d+)*)*))(?P<dw_div>\/\d+)?)')

        # r'(?P<minute>(?P<m>\d+-\d+|\d+(?:,\d+)*|\*)(?P<m_div>\/(\d+))?)\s+'
        # r'(?P<hour>(?P<h>\d+-\d+|\d+(?:,\d+)*|\*)(?P<h_div>\/(\d+))?)\s+'
        # r'(?P<day>(?P<d>\d+-\d+|\d+(?:,\d+)*|\*)(?P<d_div>\/(\d+))?)\s+'
        # r'(?P<month>(?P<mo>\d+-\d+|\d+(?:,\d+)*|\*)(?P<mo_div>\/(\d+))?)\s+'
        # r'(?P<day_of_week>(?P<dw>\d+-\d+|\d+(?:,\d+)*|\*)(?P<dw_div>\/(\d+))?)')

    every_x = re_every_x.match
    comma_list = re_comma_list.match
    valid_cron = re_valid_cron.match
    simple_cron = re_simple_cron.match

    def __init__(self, cronStr):

        if cronStr:
            # throws TypeError if not enough args
            try:

                self.__dict__.update(Cron.valid_cron(cronStr).groupdict())

            except AttributeError:

                raise InvalidCronError(result=cronStr) from None
            
            else:

                try:

                    self.__dict__.update(Cron.simple_cron(cronStr).groupdict())

                except AttributeError:
                    self.m = None
                    self.m_div = None
                    self.h = None
                    self.h_div = None
                    self.d = None
                    self.d_div = None
                    self.mo = None
                    self.mo_div = None
                    self.dw = None
                    self.dw_div = None
 
        else:
            raise EmptyCronError from None
        
        self._proper()

    def __str__(self):
        return " ".join([self.minute, self.hour, self.day, self.month, self.day_of_week])

    def _proper(self):

        if self.m_div == '/1' and self.m in ['0', '*']:
            self.m_div = None
            self.m = "*"
            self.minute = "*"

        elif self.m_div == '/60':
            self.m_div = None
            self.minute = "0" if self.m == "*" else str(min(map(int, self.m.split("-"))))

        if self.h_div == '/1':
            self.h_div = None
            self.h = "*"
            self.hour = "*"

        for base, div, full in [
            ('m', 'm_div', 'minute'),
            ('h', 'h_div', 'hour'),
            ('d', 'd_div', 'day'),
            ('mo', 'mo_div', 'month'),
            ('dw', 'dw_div', 'day_of_week')]:

            try:
                self.__dict__[base] = str(int(self.__dict__[base]))
            except (TypeError, ValueError) as e:
                continue

            if self.__dict__[div]:
                self.__dict__[full] = f"{self.__dict__[base]}{self.__dict__[div]}"
            else:
                self.__dict__[full] = self.__dict__[base]

    @property
    def optimized(self):
        skew = None
        if Cron.every_x(self.minute):
            minute = f"*{self.m_div}"
            skew = "99%"
        elif Cron.comma_list(self.minute):
            minute, _skew = self.convert_to_star(self.minute)
            skew = "99%"
            # skew = f"{_skew}m"
        else:
            minute = self.minute

        if Cron.every_x(self.hour):
            hour = f"*{self.h_div}"
            minute = "0"
            skew = "90%"
        elif Cron.comma_list(self.hour):
            hour, _skew = self.convert_to_star(self.hour)
            minute = "0"
            skew = "90%"
        else:
            hour = self.hour

        if minute == self.m and minute == '*':
            skew = "99%"

        if minute == "0" and hour == "0":
            skew = "55m"

        # if minute == self.m:
        #     minute = "0"
        #     skew = "55m"

        return " ".join([minute, hour, self.day, self.month, self.day_of_week]), skew

    @property
    def optimize_min(self):
        skew = None
        if Cron.every_x(self.minute):
            minute = f"*{self.m_div}"
            skew = "99%"
        elif Cron.comma_list(self.minute):
            minute, _skew = self.convert_to_star(self.minute)
            skew = "99%"
            # skew = f"{_skew}m"
        else:
            minute = self.minute

        return " ".join([minute, self.hour, self.day, self.month, self.day_of_week]), skew

    def convert_to_star(self, arg):
        """Takes a string in the form of comma
        separate values, or a list of integers, finds the common difference,
        then replaces the comma separated list with '*/period'

        Also returned is a 'skew' which matches the initial value of the list.

        For example, the string 5,15,25,35,45,55 would be converted to
        '*/10', skew=5

        This is done to help the search scheduler distribute searches in the
        most efficient way.

        Args:
            string (str): comma separated numerical values -- no spaces

        Returns:
            (str): star value with period ('*/5')
            (str): appropriate skew value
        """
        from statistics import mode
        if type(arg) is str:
            _tmp = sorted([x for x in map(int, arg.split(","))])
        elif type(arg) is list:
            _tmp = sorted([x for x in map(int, arg)])

        # find the deltas
        _delta = [_tmp[i+1] - _tmp[i] for i in range(len(_tmp)-1)]

        # find the most common delta
        _mode = str(int(mode(_delta)))

        # use the initial offset as the skew
        _skew = str(_tmp[0])

        return f"*/{_mode}", _skew
