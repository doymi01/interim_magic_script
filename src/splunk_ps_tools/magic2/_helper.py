from .. import *

@trace_wrapper()
def mp_helper(x, args):
    """A wrapper for multiprocessing SplunkApp classes

    Args:
        x (_type_): _description_
        args (_type_): _description_

    Returns:
        _type_: _description_
    """
    import logging
    import os
    import time
    from datetime import timedelta

    from ...common.exceptions import PSCommonBaseError
    from ..classes.splunk_app import SplunkApp

    # logger = logging.getLogger(os.path.join(*x[1], x[0]))
    logger = logging.getLogger(GLOBAL.prog)
    logger.debug("Starting")
    start_t = time.perf_counter()
    try:
        app = SplunkApp(x, args=args)
        _result = app.run()
    except PSCommonBaseError as e:
        # logger.error("Failed: %s", vars(e))
        raise e from e
    except Exception as e:
        logger.debug("Raising exception %s", repr(e))
        raise e from e