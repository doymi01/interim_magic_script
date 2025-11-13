[<spec>]
priority = <number>

@placement search-head, indexer
CHARSET = <string>
TRUNCATE = <non-negative integer>
LINE_BREAKER = <regular expression>
LINE_BREAKER_LOOKBEHIND = <integer>
SHOULD_LINEMERGE = [true|false]
BREAK_ONLY_BEFORE_DATE = [true|false]
BREAK_ONLY_BEFORE = <regular expression>
MUST_BREAK_AFTER = <regular expression>
MUST_NOT_BREAK_AFTER = <regular expression>
MUST_NOT_BREAK_BEFORE = <regular expression>
MAX_EVENTS = <integer>

@placement forwarder
EVENT_BREAKER_ENABLE = [true|false]
EVENT_BREAKER = <regular expression>
LB_CHUNK_BREAKER = <regular expression>
LB_CHUNK_BREAKER_TRUNCATE = <non-negative integer>

@placement search-head, indexer
DATETIME_CONFIG = <filename relative to $SPLUNK_HOME>
TIME_PREFIX = <regular expression>
MAX_TIMESTAMP_LOOKAHEAD = <integer>
TIME_FORMAT = <strptime-style format>
DETERMINE_TIMESTAMP_DATE_WITH_SYSTEM_TIME = <boolean>
TZ = <timezone identifier>
TZ_ALIAS = <key=value>[,<key=value>]...
MAX_DAYS_AGO = <integer>
MAX_DAYS_HENCE = <integer>
MAX_DIFF_SECS_AGO = <integer>
MAX_DIFF_SECS_HENCE = <integer>
ADD_EXTRA_TIME_FIELDS = [none | subseconds | all | <boolean>]

@placement forwarder
INDEXED_EXTRACTIONS = < CSV|W3C|TSV|PSV|JSON >
METRICS_PROTOCOL = <STATSD|COLLECTD_HTTP>
STATSD-DIM-TRANSFORMS = <statsd_dim_stanza_name1>,<statsd_dim_stanza_name2>..
STATSD_EMIT_SINGLE_MEASUREMENT_FORMAT = <boolean>
METRIC-SCHEMA-TRANSFORMS = <metric-schema:stanza_name>[,<metric-schema:stanza_name>]...
PREAMBLE_REGEX = <regex>
FIELD_HEADER_REGEX = <regex>
HEADER_FIELD_LINE_NUMBER = <integer>
FIELD_DELIMITER = <character>
HEADER_FIELD_DELIMITER = <character>
FIELD_QUOTE = <character>
HEADER_FIELD_QUOTE = <character>
TIMESTAMP_FIELDS = [ <string>,..., <string>]
FIELD_NAMES = [ <string>,..., <string>] 
MISSING_VALUE_REGEX = <regex>
JSON_TRIM_BRACES_IN_ARRAY_NAMES = <bool>

@placement search-head, indexer
TRANSFORMS-<class> = <transform_stanza_name>, <transform_stanza_name2>,...
RULESET-<class> = <transform_stanza_name>, <transform_stanza_name2>,...
RULESET_DESC-<class> = <string>

@placement search-head
REPORT-<class> = <transform_stanza_name>, <transform_stanza_name2>,...
EXTRACT-<class> = [<regex>|<regex> in <src_field>]
KV_MODE = [none|auto|auto_escaped|multi|json|xml]
MATCH_LIMIT = <integer>
DEPTH_LIMIT = <integer>
AUTO_KV_JSON = [true|false]
KV_TRIM_SPACES = true|false
CHECK_FOR_HEADER = [true|false]

@placement search-head, indexer
SEDCMD-<class> = <sed script>

@placement search-head
FIELDALIAS-<class> = (<orig_field_name> AS <new_field_name>)+
EVAL-<fieldname> = <eval statement>
LOOKUP-<class> = $TRANSFORM (<match_field> (AS <match_field_in_event>)?)+ (OUTPUT|OUTPUTNEW (<output_field> (AS <output_field_in_event>)? )+ )?

@placement forwarder
NO_BINARY_CHECK = [true|false]
detect_trailing_nulls = [auto|true|false]

@placement search-head, indexer
SEGMENTATION = <segmenter>

@placement search-head
SEGMENTATION-<segment selection> = <segmenter>

@placement forwarder
CHECK_METHOD = [endpoint_md5|entire_md5|modtime]
initCrcLength = <integer>
PREFIX_SOURCETYPE = [true|false]
sourcetype = <string>

@placement search-head
rename = <string>

@placement forwarder
invalid_cause = <string>
is_valid = [true|false]
force_local_processing = <boolean>
unarchive_cmd = <string>
unarchive_sourcetype = <string>
LEARN_SOURCETYPE = [true|false]
LEARN_MODEL = [true|false]
termFrequencyWeightedDist = <boolean>
maxDist = <integer>
MORE_THAN<optional_unique_value>_<number> = <regular expression> (empty)
LESS_THAN<optional_unique_value>_<number> = <regular expression> (empty)

@placement search-head, indexer
ANNOTATE_PUNCT = [true|false]

@placement forwarder
HEADER_MODE = <empty> | always | firstline | none
_actions = <string>
pulldown_type = <bool>
given_type = <string>

@placement search-head
description = <string>
category = <string>
