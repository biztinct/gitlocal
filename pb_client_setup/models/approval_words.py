"""Presentation only. The offline seed check also uses these functions."""


def lower_first(text):
    return text[:1].lower() + text[1:] if not text[:2].isupper() else text


def actor(env, who, roles, names, groups, scoped):
    mode = who.get('mode')
    if mode == 'role':
        key = who.get('role')
        label = roles.get(key) or env._('Approver')
        if label == 'Finance approver':
            label = env._('Finance')
        elif label == 'Approver':
            label = env._('the person in the Approver role')
        elif label in ('Country director', 'Payroll manager', 'Head of pay', 'Scheme owner',
                       'Finance controller', 'Platform owner', 'Equipment team'):
            label = env._('the %(role)s', role=lower_first(label))
        if who.get('scope') == 'grouping':
            ref = who.get('grouping')
            return env._('%(role)s by %(group)s', role=label,
                         group=groups.get(ref) or groups.get(str(ref)) or env._('Part of the business'))
        if who.get('scope') == 'area':
            return env._('%(role)s for this area', role=label)
        return env._('%(role)s for the whole company', role=label) if key in scoped else label
    if mode == 'manager':
        return env._('their manager')
    if mode == 'skip':
        return env._("their manager's manager")
    if mode == 'people':
        people = [names.get(uid, env._('Unavailable person')) for uid in who.get('user_ids', [])]
        joined = ', '.join(people)
        if len(people) > 1:
            return env._('everyone in %(people)s', people=joined) if who.get('all') else env._(
                'any one of %(people)s', people=joined)
        return joined or env._('Nobody yet')
    if mode == 'country':
        return env._('the approver for their country of work')
    if mode == 'preparer':
        return env._('the person who sent it in')
    if mode == 'team':
        return env._('any one of %(people)s', people=who.get('label') or env._('the team'))
    if who.get('slot') == 'manager_or_hr':
        return env._('their manager (or HR if their manager sent it in)')
    if who.get('slot') == 'country_head':
        return env._('the country head')
    if who.get('slot') == 'ceo':
        return env._('the CEO')
    return who.get('label') or env._('Approver')


def conditional(env, text, condition, labels):
    key, op, value = condition['fact'], condition['op'], condition['value']
    if isinstance(value, bool):
        yes = value if op == 'eq' else not value
        if yes and key in ('has_manager', 'lp_has_manager', 'lp_has_manager2'):
            return env._('%(step)s (only if they have a sign-in)', step=text)
        phrases = {
            'touches_pay': env._('the change affects pay'),
            'touches_bank': env._('the change affects bank details'),
            'above_guidance': env._('the pay rise is above the guideline'),
            'needs_check': env._('they change their own day or the change is at least 15 minutes'),
            'needs_manager': env._('the country head is not their manager and the CEO is not deciding'),
            'ceo_route': env._('the CEO needs to decide'),
            'named_approver': env._('the company has named an approver'),
            'lp_has_head': env._('they have a department head'),
            'lp_extra_hr': env._('HR also needs to approve'),
            'lp_extra_payroll': env._('payroll also needs to approve'),
        }
        if key == 'ceo_route' and not yes:
            phrase = env._('the CEO does not need to decide')
        else:
            phrase = phrases.get(key) or lower_first(labels.get(key) or env._('the condition applies'))
            if not yes:
                phrase = env._('this is not the case: %(condition)s', condition=phrase)
    elif key == 'amount' and op == 'gt' and str(value).partition(' ')[0] == '0':
        phrase = env._('there is a cost')
    elif key == 'validation_type' and op == 'in' and condition.get('choices') == ['manager', 'both']:
        phrase = env._('the leave type needs manager approval')
    elif key == 'validation_type' and op == 'in' and condition.get('choices') == ['hr', 'both']:
        phrase = env._('the leave type needs HR approval')
    elif key == 'verdict' and op == 'in' and condition.get('choices') == ['fail', 'terminate']:
        phrase = env._('the person fails or their employment ends')
    else:
        operator = {'gt': env._('is more than'), 'gte': env._('is at least'), 'eq': env._('is'),
                    'ne': env._('is not'), 'lt': env._('is less than'), 'lte': env._('is at most'),
                    'in': env._('is one of'), 'not_in': env._('is not one of')}[op]
        phrase = env._('%(fact)s %(op)s %(value)s', fact=lower_first(labels.get(key) or env._('Value')),
                       op=operator, value=value)
    return env._('%(step)s, only when %(condition)s', step=text, condition=phrase)


def action(env, who, kind):
    return env._('%(who)s checks it', who=who) if kind == 'review' else env._('%(who)s approves', who=who)


def join_steps(env, parts):
    if not parts:
        return env._('No approval needed')
    sentence = parts[0][:1].upper() + parts[0][1:]
    for part in parts[1:]:
        sentence = env._('%(first)s, then %(next)s', first=sentence, next=part)
    return sentence + '.'


def sentence(env, route, roles, names, labels, groups, scoped, money):
    if [(step['kind'], step['who'].get('slot'), step.get('condition')) for step in route['steps']] == [
            ('approve', None, dict(fact='needs_manager', op='eq', value=True)),
            ('approve', 'country_head', dict(fact='ceo_route', op='eq', value=False)),
            ('approve', 'ceo', dict(fact='ceo_route', op='eq', value=True)),
            ('notify', 'hr', None)] and route['steps'][0]['who'].get('mode') == 'manager' and not route['tiers']['enabled']:
        return env._('The CEO approves requests that need their decision. Otherwise, their manager approves, then the country head. If their manager is the country head, they approve once. HR is told.')
    parts = []
    for step in route['steps']:
        if step['kind'] == 'notify':
            continue
        if step['kind'] == 'fast':
            parts.append(env._('No approval needed'))
            continue
        who = step['who']
        subject = actor(env, who, roles, names, groups, scoped)
        condition = step.get('condition')
        if (condition or {}).get('fact') == 'named_approver' and who.get('mode') == 'manager':
            subject = env._('the person the company chose')
        if step.get('title') == 'The hiring manager' and who.get('mode') == 'manager':
            subject = env._('the hiring manager')
        text = action(env, subject, step['kind'])
        if who.get('missing_manager') == 'next' and not condition:
            text = env._('%(step)s (if they have a manager)', step=text)
        if route['tiers'].get('enabled') and step.get('min_amount'):
            text = env._('%(step)s for amounts of %(amount)s or more', step=text, amount=money(step['min_amount']))
        if condition:
            text = conditional(env, text, condition, labels)
        parts.append(text)
    result = join_steps(env, parts)
    if any(step['kind'] == 'notify' for step in route['steps']):
        result += ' ' + env._('Other people are told along the way.')
    return result
