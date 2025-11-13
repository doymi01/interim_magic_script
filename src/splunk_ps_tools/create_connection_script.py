
# #!/bin/bash
# STACK=stackname

# # DOMAIN=<<splunkcloudgc.com OR splunkcloud.com>>

# # DOMAIN=splunkcloudgc.com
# DOMAIN=splunkcloud.com

# # REGION=<<AWS REGION>>
# REGION=us-east-1

# # for govcloud and GCP the prefixes are "dotted"
# # ES=es.
# # ITSI=itsi.
# # IDM=idm.

# # for AWS commercial the prefixes are "dashed"
# ES=es-
# ITSI=itsi-
# IDM=idm-

# echo "Validating Connectivity from $(hostname)"
# echo ""

# IDX_IP_LIST=$(for i in inputs{1..15}.${STACK}.${DOMAIN}; do nslookup ${i} | grep Address: | grep -v "#53"; done | sort -u | awk '{print $2}')
# SH_IP_LIST=$(nslookup ${STACK}.${DOMAIN} | grep Address: | grep -v "#53" | sort -u | awk '{print $2}')
# ES_IP_LIST=$(nslookup ${ES}${STACK}.${DOMAIN} | grep Address: | grep -v "#53" | sort -u | awk '{print $2}')
# ITSI_IP_LIST=$(nslookup ${ITSI}${STACK}.${DOMAIN} | grep Address: | grep -v "#53" | sort -u | awk '{print $2}')
# IDM_IP_LIST=$(nslookup ${IDM}${STACK}.${DOMAIN} | grep Address: | grep -v "#53" | sort -u | awk '{print $2}')

# echo "Checking Indexer Connectivity on port 9997..."
# for ip in ${IDX_IP_LIST}; do
#     echo "Q" | timeout 10 openssl s_client -connect ${ip}:9997 >/dev/null 2>&1 </dev/null && echo ${ip}:9997 SUCCESS || RESULT=$?; if [ "$RESULT" == "124" ]; then echo ${ip}:9997 FAILURE; else echo ${ip}:9997 SUCCESS; fi 
#     done

# echo ""
# echo "Checking Public IP..."
#     echo "My Public IP: $(curl https://checkip.amazonaws.com 2>/dev/null)"

# echo ""
# echo "Checking REST Connectivity to ${STACK}.${DOMAIN} on port 8089..."
# for ip in ${SH_IP_LIST}; do
#     echo "Q" | timeout 10 openssl s_client -connect ${ip}:8089 >/dev/null 2>&1 </dev/null && echo ${ip}:8089 SUCCESS || echo ${ip}:8089 FAILURE
#     done

# echo ""
# echo "Checking REST Connectivity to ${ES}${STACK}.${DOMAIN} on port 8089..."
# for ip in ${ES_IP_LIST}; do
#     echo "Q" | timeout 10 openssl s_client -connect ${ip}:8089 >/dev/null 2>&1 </dev/null && echo ${ip}:8089 SUCCESS || echo ${ip}:8089 FAILURE
#     done

# echo ""
# echo "Checking REST Connectivity to ${ITSI}${STACK}.${DOMAIN} on port 8089..."
# for ip in ${ITSI_IP_LIST}; do
#     echo "Q" | timeout 10 openssl s_client -connect ${ip}:8089 >/dev/null 2>&1 </dev/null && echo ${ip}:8089 SUCCESS || echo ${ip}:8089 FAILURE
#     done

# echo ""
# echo "Checking REST Connectivity to ${IDM}${STACK}.${DOMAIN} on port 8089..."
# for ip in ${IDM_IP_LIST}; do
#     echo "Q" | timeout 10 openssl s_client -connect ${ip}:8089 >/dev/null 2>&1 </dev/null && echo ${ip}:8089 SUCCESS || echo ${ip}:8089 FAILURE
#     done

# echo ""
# echo "Checking UI Connectivity on port 443..."
# for ip in ${SH_IP_LIST} ${ES_IP_LIST} ${ITSI_IP_LIST} ${IDM_IP_LIST}; do
#     echo "Q" | timeout 10 openssl s_client -connect ${ip}:443 >/dev/null 2>&1 </dev/null && echo ${ip}:443 SUCCESS || echo ${ip}:443 FAILURE
#     done

# echo ""
# echo "Checking AWS Migration Connectivity on port 443..."
# for dest in s3.${REGION}.amazonaws.com kms.${REGION}.amazonaws.com; do
#     echo "Q" | timeout 10 openssl s_client -connect ${dest}:443 >/dev/null 2>&1 </dev/null && echo ${dest}:443 SUCCESS || echo ${dest}:443 FAILURE
#     done

# echo ""
# echo "Checking GCP Migration Connectivity on port 443..."
# for dest in storage.googleapis.com accounts.google.com oauth2.googleapis.com www.googleapis.com; do
#     echo "Q" | timeout 10 openssl s_client -connect ${dest}:443 >/dev/null 2>&1 </dev/null && echo ${dest}:443 SUCCESS || echo ${dest}:443 FAILURE
#     done

import logging
import os
import sys
from datetime import datetime

from splunk_ps_tools.common import baseLoggerConfig, GLOBAL

def main(args):

    if args.environment == 'aws':
        sep = '-'
    else:
        sep = '.'

    with open(os.path.join(os.getcwd(), args.stackname + '-connection-test.sh'), 'w') as f:
        f.write(f"#!/bin/bash\nSTACK={args.stackname}\n")
        if args.environment == 'govcloud':
            f.write("DOMAIN=splunkcloudgc.com\n")
        else:
            f.write("DOMAIN=splunkcloud.com\n")
        f.write(f"ES=es{sep}\nITSI=itsi{sep}\nIDM=idm{sep}\n")
        f.write("""SH_IP_LIST=$(nslookup ${STACK}.${DOMAIN} | grep Address: | grep -v "#53" | sort -u | awk '{print $2}')\n""")
        f.write("""ES_IP_LIST=$(nslookup ${ES}${STACK}.${DOMAIN} | grep Address: | grep -v "#53" | sort -u | awk '{print $2}')\n""")
        f.write("""ITSI_IP_LIST=$(nslookup ${ITSI}${STACK}.${DOMAIN} | grep Address: | grep -v "#53" | sort -u | awk '{print $2}')\n""")
        f.write("""IDM_IP_LIST=$(nslookup ${IDM}${STACK}.${DOMAIN} | grep Address: | grep -v "#53" | sort -u | awk '{print $2}')\n""")
        f.write("""IDX_IP_LIST=$(for i in inputs{1..15}.${STACK}.${DOMAIN}; do nslookup ${i} | grep Address: | grep -v "#53"; done | sort -u | awk '{print $2}')\n""")
        f.write("""echo "Validating Connectivity from $(hostname)"\necho ""\n""")
        f.write("""echo "Checking Indexer Connectivity on port 9997..."\n""")
        f.write("""for ip in ${IDX_IP_LIST}; do\n""")
        f.write("""  echo "Q" | timeout 10 openssl s_client -connect ${ip}:9997 >/dev/null 2>&1 </dev/null && echo ${ip}:9997 SUCCESS || RESULT=$?; if [ "$RESULT" == "124" ]; then echo ${ip}:9997 FAILURE; else echo ${ip}:9997 SUCCESS; fi\n""")
        f.write("""  done\n""")
        f.write("""echo ""\necho "Checking UI Connectivity to ${STACK}.${DOMAIN} on port 443..."\n""")
        f.write("""for ip in ${SH_IP_LIST}; do\n""")
        f.write("""  echo "Q" | timeout 10 openssl s_client -connect ${ip}:443 >/dev/null 2>&1 </dev/null && echo ${ip}:443 SUCCESS || echo ${ip}:443 FAILURE\n""")
        f.write("""  done\n""")
        if args.rest:
            f.write("""echo ""\necho "Checking REST Connectivity to ${STACK}.${DOMAIN} on port 8089..."\n""")
            f.write("""for ip in ${SH_IP_LIST}; do\n""")
            f.write("""  echo "Q" | timeout 10 openssl s_client -connect ${ip}:8089 >/dev/null 2>&1 </dev/null && echo ${ip}:8089 SUCCESS || echo ${ip}:8089 FAILURE\n""")
            f.write("""  done\n""")

        for x in args.include:
            f.write(f"""echo ""\necho "Checking UI Connectivity to ${{{x.upper()}}}${{STACK}}.${{DOMAIN}} on port 443..."\n""")
            f.write(f"""for ip in ${{{x.upper()}_IP_LIST}}; do\n""")
            f.write("""  echo "Q" | timeout 10 openssl s_client -connect ${ip}:443 >/dev/null 2>&1 </dev/null && echo ${ip}:443 SUCCESS || echo ${ip}:443 FAILURE\n""")
            f.write("""  done\n""")
            if args.rest:
                f.write(f"""echo ""\necho "Checking REST Connectivity to ${{{x.upper()}}}${{STACK}}.${{DOMAIN}} on port 8089..."\n""")
                f.write(f"""for ip in ${{{x.upper()}_IP_LIST}}; do\n""")
                f.write("""  echo "Q" | timeout 10 openssl s_client -connect ${ip}:8089 >/dev/null 2>&1 </dev/null && echo ${ip}:8089 SUCCESS || echo ${ip}:8089 FAILURE\n""")
                f.write("""  done\n""")

        if args.hdm:
            if args.environment in ['aws', 'govcloud']:
                f.write(f"REGION={args.region}\n")
                f.write("""echo ""\necho "Checking AWS Migration Connectivity to ${REGION} on port 443..."\n""")
                f.write("""for dest in s3.${REGION}.amazonaws.com kms.${REGION}.amazonaws.com; do\n""")
                f.write("""  echo "Q" | timeout 10 openssl s_client -connect ${dest}:443 >/dev/null 2>&1 </dev/null && echo ${dest}:443 SUCCESS || echo ${dest}:443 FAILURE\n""")
                f.write("""  done\n""")
            else:
                f.write("""echo ""\necho "Checking GCP Migration Connectivity on port 443..."\n""")
                f.write("""for dest in storage.googleapis.com accounts.google.com oauth2.googleapis.com cloudkms.googleapis.com www.googleapis.com; do\n""")
                f.write("""  echo "Q" | timeout 10 openssl s_client -connect ${dest}:443 >/dev/null 2>&1 </dev/null && echo ${dest}:443 SUCCESS || echo ${dest}:443 FAILURE\n""")
                f.write("""  done\n""")
        
        print("Send this script to the customer to validate connectivity")

def cli():
    import argparse
    from tempfile import gettempdir

    _cli = argparse.ArgumentParser(description="Generate a connectivity test script for a stack")
    _cli.add_argument('stackname', help='The short name of the stack', metavar='STACK_NAME')
    _cli.add_argument('-e', '--environment', help='The stack provider', choices=['aws', 'govcloud', 'gcp'], default='aws')
    _cli.add_argument('--hdm', help='Historical Data Migration', action='store_true')
    _cli.add_argument('--region', help='AWS Region for data migration')
    _cli.add_argument('--rest', help="Also validate connecions on 8089", action='store_true')
    _cli.add_argument('-i', '--include', help='Include premium solutions (use multiple e.g. -i es -i itsi)', choices=['es', 'itsi', 'idm'], action='append', default=[])
    _cli.add_argument('-V', '--version', help='returns the installed version', action='version', version=f'{_cli.prog} {GLOBAL.__version__}')
    # logging
    _cli.add_argument('-l', '--log_level', help='set the log level', default=logging.INFO)
    _cli.add_argument('-f', '--log_dir', help='set the log file')
    _cli.add_argument('-v', '--verbose', help='increase the verbosity of logging', action='store_true')
    _cli.add_argument('-d', '--debug', help='sets debug logging', action='store_true')

    args = _cli.parse_args()

    GLOBAL.prog = _cli.prog

    if args.debug:
        args.log_level = logging.DEBUG

    if args.hdm and args.environment in ['aws', 'govcloud'] and not args.region:
        sys.exit("--region must be specified for aws historical data migration tests")

    # setup the loggers
    baseLoggerConfig(log_level=args.log_level, prog=_cli.prog, log_dir=args.log_dir)
    logger = logging.getLogger(GLOBAL.prog)

    return sys.exit(main(args))

if __name__ == "__main__":
    cli()
