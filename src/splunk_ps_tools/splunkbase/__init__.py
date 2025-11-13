
import os
import re
import time

from requests import Session

from ..common import PSCommonBaseClass, PSToolsResult
from ..common.exceptions import *

SPLUNKBASE_URL = "https://splunkbase.splunk.com/api"
SPLUNKAPI_AUTH = "https://api.splunk.com/2.0/rest/login/splunk"
SPLUNKBASE_AUTH = SPLUNKBASE_URL + "/account:login"
SPLUNKBASE_SESSION_LIMIT = 10
SPLUNKBASE_RESULT_LIMIT = 100

AI_URL = "https://appinspect.splunk.com"
AI_VALIDATE = AI_URL + "/v1/app/validate"
AI_STATUS = AI_URL + "/v1/app/validate/status/{request_id}"
AI_REPORT = AI_URL + "/v1/app/report/{request_id}"
AI_INFO = AI_URL + "/v1/info"
AI_PING = AI_URL + "/v1/ping"

REVIEW_AUTH = "https://review.us.appinspect.splunk.com/api/1.0/login"
REVIEW_UPLOAD = "https://review.us.appinspect.splunk.com/api/1.0/tickets"

class SplunkbaseConnectionError(Exception):
    pass

class SplunkbaseAuthenticationError(Exception):
    pass

class BaseClassSplunkbase(PSCommonBaseClass,Session):

    re_auth_token = re.compile(r"\<id\>([a-z0-9]*)\<\/id\>")

    def __init__(self, *args, **kwargs):
        PSCommonBaseClass.__init__(self)
        Session.__init__(self)
        self.headers.update({"User-Agent": "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:109.0) Gecko/20100101 Firefox/112.0"})
        self._tokenstore = os.path.expanduser(os.path.join('~', '.pstools', 'splunkbase', 'auth'))

    def login(self, user, passwd):
        from requests.exceptions import JSONDecodeError

        try:
            response = self.get(SPLUNKAPI_AUTH, auth=(user, passwd))
        except Exception as e:
            # return None
            return PSToolsResult(False, msg=repr(e))

        try:
            self.headers.update({'Authorization': "Bearer {}".format(response.json().get("data").get("token"))})
        except AttributeError:
            return PSToolsResult(False, msg=response.content)
            # raise SplunkbaseAuthenticationError('API Authentcation Failure') from None
        except JSONDecodeError:
            # return None
            return PSToolsResult(False, msg=response.content)

        try:
            response = self.post(SPLUNKBASE_AUTH, data={'username': user, 'password': passwd})
        except Exception as e:
            # return None
            return PSToolsResult(False, msg=repr(e))

        try:
            token = BaseClassSplunkbase.re_auth_token.search(response.text).group(1)
        except AttributeError:
            return PSToolsResult(False, msg=response.content)
            # raise SplunkbaseAuthenticationError('Splunkbase Authentication Failure') from None

        self.headers.update({'X-Auth-Token': token})
        # self.user = user
        # self.password = passwd

class Splunkbase(BaseClassSplunkbase):

    def __init__(self):
        super(Splunkbase, self).__init__()
        self._cache = {}

    def _payload(resp):
        with resp:
            for chunk in resp.iter_content(chunk_size=1024 * 1024):
                yield chunk

    def download_app(self, path):
        attempts = 0
        resp = self.get(path, stream=True)
        with resp as s:
            s.raise_for_status()
            for chunk in s.iter_content(chunk_size=1024 * 1024):
                yield chunk

    def build_offline(self, retries=3):

        offset = 0

        while True:

            attempts = 0
            url = f"{SPLUNKBASE_URL}/v1/app/?limit={SPLUNKBASE_RESULT_LIMIT}&offset={offset}$include=releases,releases.splunk_compatibility,releases.product_compatibility,support"

            while True:
                if attempts > retries:
                    raise SplunkbaseConnectionError('Unable to connect to splunkbase') from None
                time.sleep(attempts)
                try:
                    resp = self.get(url)
                except:
                    attempts += 1
                    continue
                if resp.status_code != 200:
                    attempts +=1
                    continue
                else:
                    break

            if resp.json()['total'] > 0:
                result = resp.json()['results'][0]
                _result = {
                    'appid': result['appid'],
                    'title': result['title'],
                    'uid': int(result['uid']),
                    'license_url': result['license_url'],
                    'description': result['description'],
                    'support': result['support'],
                    'is_archived': result['is_archived']
                }
                if len(result['releases']) > 0:

                    cloud_versions = [ x for x in result.get('releases', []) if 'Splunk Cloud' in x['product_compatibility']]
                    if cloud_versions:
                        cloud_approved_version = cloud_versions[0]['title']
                    else:
                        cloud_approved_version = None

                    _result.update({
                        'latest_version': result['releases'][0]['title'],
                        # 'cloud_approved_version': (lambda x: x if 'Splunk Cloud' in result['releases'][0]['product_compatibility'] else None)(result['releases'][0]['title']),
                        'cloud_approved_version': cloud_approved_version,
                        'cloud_versions': cloud_versions,
                        'platform': str(result['releases'][0]['platform']),
                        'path': result['releases'][0]['path'],
                        'splunk': str(result['releases'][0]['splunk_compatibility']),
                    })

                else:
                    _result.update({
                        'latest_version': None,
                        'cloud_approved_version': None,
                        'platform': None,
                        'path': None,
                        'splunk': None,
                    })
            else:
                # end of results
                # write the file
                pass

    def search(self, appid, retries=3):
        
        from urllib.parse import quote

        # added to catch bad app names before searching splunkbase
        safe_appid = quote(appid, safe="")

        # check the cache first
        if self._cache.get(appid) is None:

            attempts = 0
            url = f"{SPLUNKBASE_URL}/v1/app/?appid={safe_appid}&include=releases,releases.splunk_compatibility,releases.product_compatibility,support"
            while True:
                if attempts > retries:
                    raise SplunkbaseConnectionError('Unable to connect to splunkbase') from None
                time.sleep(attempts)
                try:
                    resp = self.get(url)
                except:
                    attempts += 1
                    continue
                if resp.status_code != 200:
                    attempts +=1
                    continue
                else:
                    break

            if resp.json()['total'] > 0:
                result = resp.json()['results'][0]
                _result = {
                    'appid': result['appid'],
                    'title': result['title'],
                    'uid': int(result['uid']),
                    'license_url': result['license_url'],
                    'description': result['description'],
                    'support': result['support'],
                    'is_archived': result['is_archived']
                }
                if len(result['releases']) > 0:

                    cloud_versions = [ x for x in result.get('releases', []) if 'Splunk Cloud' in x['product_compatibility']]
                    if cloud_versions:
                        cloud_approved_version = cloud_versions[0]['title']
                    else:
                        cloud_approved_version = None

                    _result.update({
                        'latest_version': result['releases'][0]['title'],
                        # 'cloud_approved_version': (lambda x: x if 'Splunk Cloud' in result['releases'][0]['product_compatibility'] else None)(result['releases'][0]['title']),
                        'cloud_approved_version': cloud_approved_version,
                        'cloud_versions': cloud_versions,
                        'platform': str(result['releases'][0]['platform']),
                        'path': result['releases'][0]['path'],
                        'splunk': str(result['releases'][0]['splunk_compatibility']),
                    })
                    # if not _result['cloud_approved_version']:
                    #     for release in [ x for x in result.get('releases', []) if 'Splunk Cloud' in x['product_compatibility']]:
                    #         _result.update({
                    #             'cloud_approved_version': release['title'],
                    #             'platform': release['platform'],
                    #             'path': release['path'],
                    #             'splunk': str(release['splunk_compatibility'])
                    #         })
                    #         break
                else:
                    _result.update({
                        'latest_version': None,
                        'cloud_approved_version': None,
                        'platform': None,
                        'path': None,
                        'splunk': None,
                    })

                self._cache.update({appid: _result})
            else:
                self._cache.update({appid: "custom"})

        return (lambda x: None if x == 'custom' else x)(self._cache[appid])

class Appinspect():
    pass