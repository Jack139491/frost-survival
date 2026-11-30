# 回測報告 night_k0.8_m5.0_x2.0_A

參數:`Params(k_slope=0.8, min_r_mult=5.0, max_r_atr=2.0, exit_mode='A', htf_filter=False)`,時段:night

## 夜盤驗證 2024-12-01 ~ 2025-12-31

```
trades             51.000
win_rate            0.353
net_total       -3987.000
net_per_trade     -78.176
avg_r              -0.136
profit_factor       0.736
max_drawdown     6290.000
avg_stop_pts       51.529
trade_days         43.000
worst_day       -1054.000
```

被篩掉的訊號:`{'min_stop': 470, 'max_stop_atr': 47, 'max_trade_loss': 0, 'day_loss': 0, 'halted': 0, 'gap': 0}`

### 依 side

```
       trades  win_rate  net_total  net_per_trade
side                                             
long       23     0.348    -1132.0          -49.0
short      28     0.357    -2855.0         -102.0
```

### 依 kind

```
        trades  win_rate  net_total  net_per_trade
kind                                              
big         25     0.360    -1303.0          -52.0
engulf      12     0.417     -892.0          -74.0
pin         14     0.286    -1792.0         -128.0
```

### 依 position

```
          trades  win_rate  net_total  net_per_trade
position                                            
touch         51     0.353    -3987.0          -78.0
```

### 依 reason

```
        trades  win_rate  net_total  net_per_trade
reason                                            
early       24     0.375    -2312.0          -96.0
stop        18     0.000   -10328.0         -574.0
target       8     1.000     7405.0          926.0
time         1     1.000     1248.0         1248.0
```

### 依 hour

```
      trades  win_rate  net_total  net_per_trade
hour                                            
0          8     0.250    -1668.0         -208.0
1          3     0.333     -970.0         -323.0
2          6     0.333       61.0           10.0
3          2     1.000     1888.0          944.0
15         1     1.000       80.0           80.0
17         4     0.250    -1627.0         -407.0
18         4     0.500      594.0          148.0
19         2     0.000     -936.0         -468.0
20         3     0.667      620.0          207.0
21         2     0.000     -840.0         -420.0
22        10     0.300      339.0           34.0
23         6     0.333    -1528.0         -255.0
```

### 依 month

```
         trades  win_rate  net_total  net_per_trade
month                                              
2024-12       1     0.000     -250.0         -250.0
2025-01       4     0.250    -1510.0         -378.0
2025-02       2     0.500     -370.0         -185.0
2025-03       8     0.250     -976.0         -122.0
2025-04       9     0.222    -3082.0         -342.0
2025-06       1     1.000     1302.0         1302.0
2025-07       1     1.000      511.0          511.0
2025-10      11     0.455      429.0           39.0
2025-11      10     0.400      247.0           25.0
2025-12       4     0.250     -288.0          -72.0
```

## 夜盤驗證 2026-01-01 ~ 2026-12-31

```
trades             218.000
win_rate             0.335
net_total       -24713.000
net_per_trade     -113.362
avg_r               -0.140
profit_factor        0.747
max_drawdown     26867.000
avg_stop_pts        67.853
trade_days         132.000
worst_day        -2802.000
```

被篩掉的訊號:`{'min_stop': 121, 'max_stop_atr': 54, 'max_trade_loss': 18, 'day_loss': 0, 'halted': 2, 'gap': 0}`

### 依 side

```
       trades  win_rate  net_total  net_per_trade
side                                             
long      110     0.345    -3321.0          -30.0
short     108     0.324   -21392.0         -198.0
```

### 依 kind

```
        trades  win_rate  net_total  net_per_trade
kind                                              
big         41     0.293    -8373.0         -204.0
engulf      57     0.351    -7124.0         -125.0
pin        120     0.342    -9216.0          -77.0
```

### 依 position

```
          trades  win_rate  net_total  net_per_trade
position                                            
touch        218     0.335   -24713.0         -113.0
```

### 依 reason

```
        trades  win_rate  net_total  net_per_trade
reason                                            
early       42     0.286   -10594.0         -252.0
stop       114     0.000   -83621.0         -734.0
target      56     1.000    67684.0         1209.0
time         6     0.833     1818.0          303.0
```

### 依 hour

```
      trades  win_rate  net_total  net_per_trade
hour                                            
0         11     0.273     -914.0          -83.0
1         14     0.357    -1092.0          -78.0
2          8     0.250    -1080.0         -135.0
3         11     0.636     2650.0          241.0
4          6     0.167    -3070.0         -512.0
15        10     0.300    -2682.0         -268.0
16        44     0.432      -16.0           -0.0
17         6     0.167    -1760.0         -293.0
18        12     0.417      682.0           57.0
19        10     0.200     -870.0          -87.0
20        13     0.385     1724.0          133.0
21        27     0.148   -11261.0         -417.0
22        24     0.458     1960.0           82.0
23        22     0.227    -8984.0         -408.0
```

### 依 month

```
         trades  win_rate  net_total  net_per_trade
month                                              
2026-01       3     0.000    -1846.0         -615.0
2026-02       9     0.556     2808.0          312.0
2026-03      26     0.308    -6374.0         -245.0
2026-04      22     0.409     -824.0          -37.0
2026-05      27     0.370    -2111.0          -78.0
2026-06      20     0.250    -2412.0         -121.0
2026-07      36     0.306    -8518.0         -237.0
2026-08      21     0.286     -248.0          -12.0
2026-09      23     0.304    -4202.0         -183.0
2026-10      15     0.467     2676.0          178.0
2026-11      16     0.312    -3662.0         -229.0
```
