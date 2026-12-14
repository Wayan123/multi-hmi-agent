"""Closed, offline tank trainer. Operator input cannot change addresses or actions."""


def plan_process(args):
    if args != {}:
        raise ValueError('The offline tank trainer takes an empty object')
    return dict(windows=[10, 11, 12, 13], routes=[[10, 11], [10, 12], [10, 13], [11, 10], [12, 10], [13, 10]],
                level='LW410', acknowledge='LW411', threshold=70, interval_ms=1000,
                recipes=[20, 50, 80], recipe='TankLevels.Level', history='HMI memory (10000 limited)',
                macro='''macro_command main()
unsigned short level = 0
GetData(level, "Local HMI", RECIPE, "TankLevels.Level")
if level == 20 or level == 50 or level == 80 then
  SetData(level, "Local HMI", LW, 410, 1)
end if
end macro_command''')


def verify_process(evidence):
    plan = plan_process({})
    if sorted(evidence['routes']) != plan['routes']:
        raise ValueError('Missing base window transition')
    if evidence['transfers'] != [[0, 0, 0, 20], [1, 20, 20, 50], [2, 50, 50, 80]]:
        raise ValueError('Selecting a row must not change the level until Apply')
    if evidence['alarms'] != [[70, 'normal'], [80, 'active'], [80, 'acknowledged'], [20, 'recovered']]:
        raise ValueError('Incomplete alarm cycle')
    trend = evidence['trend']
    if ([v for _, v in trend] != plan['recipes'] or
            not all(1 <= b[0] - a[0] <= 30 for a, b in zip(trend, trend[1:]))):
        raise ValueError('Missing timed trend levels')
    if evidence['returns'] != [[v, v] for v in plan['recipes']]:
        raise ValueError('Level changed on navigation')
    return True
