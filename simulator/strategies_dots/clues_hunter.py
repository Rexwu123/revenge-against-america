# FILENAME: clues_hunter.py
# 打法名：线索猎人流
# 思路：优先抢海岸收集线索，线索不足时军事必修 fort，之后转 drill 配合内政外交

def _pick(actions, preferred):
    for pid in preferred:
        for a in actions:
            if a['id'] == pid and not a['blocked']:
                return pid
    for a in actions:
        if not a['blocked']:
            return a['id']
    for a in actions:
        if a.get('fallback'):
            return a['id']
    return actions[0]['id']

def choose(state):
    # 线索猎人流：clues<2 时军事必修 fort 抢 coast>=3；打完图后转 drill；内政 tax+levy；外交 neighbors
    chart = state['coast'] >= 3 and state['clues'] >= 2 and not state['chart_used'] and state['army'] < 100
    mil = ['fort'] if state['clues'] < 2 or state['coast'] < 3 else ['drill']
    return {'internal': _pick(state['actions']['internal'], ['tax', 'levy']), 'military': _pick(state['actions']['military'], mil), 'diplo': _pick(state['actions']['diplo'], ['neighbors']), 'chart': chart}
