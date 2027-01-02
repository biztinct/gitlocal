"""Rules shared by the administrator's preview and final press."""
import hmac
from datetime import datetime, timedelta


_WINDOW = timedelta(minutes=15)
_TEAM_ONLY = {'site_brand', 'people_scope', 'hiring_people', 'payai_actions', 'policy_questions',
              'other_name_account', 'pay_change_alert', 'sheet_details', 'self_service_time',
              'approval_holders', 'approval_cover'}


def permitted(mode, key, pack):
    if key in ('WS-19', 'CO-05', 'AP-50', 'AP-56', 'AP-57', 'AR-03', 'AR-04') or pack.private_current or pack.name in _TEAM_ONLY:
        return False
    # A new subclass must declare its own sensitivity.
    level = type(pack).__dict__.get('sensitivity')
    return (mode == 'everyday' and level == 'everyday'
            or mode == 'all' and level in ('everyday', 'pay', 'approvals', 'access'))


def matches(token, expected):
    return isinstance(token, str) and token.isascii() and hmac.compare_digest(token, expected)


def confirmed(ticks, offered):
    return isinstance(ticks, list) and all(isinstance(x, str) for x in ticks) and sorted(ticks) == sorted(offered)


def needs_password(last, grant, now):
    return (last.get('grant') != grant or not last.get('at')
            or datetime.fromisoformat(last['at']) <= now - _WINDOW)


def recent_failures(failures, now):
    since = str(now - _WINDOW)
    return [t for t in failures if t > since] + [str(now)]
