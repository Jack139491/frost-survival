# 回測報告 k0.8_m5.0_x2.0_A_htf

參數:`Params(k_slope=0.8, min_r_mult=5.0, max_r_atr=2.0, exit_mode='A', htf_filter=True)`

## 樣本內 2024-12-01 ~ 2025-12-31

```
trades             33.000
win_rate            0.364
net_total        3138.000
net_per_trade      95.091
avg_r               0.046
profit_factor       1.314
max_drawdown     2664.000
avg_stop_pts       52.758
trade_days         29.000
worst_day       -1116.000
```

被篩掉的訊號:`{'min_stop': 69, 'max_stop_atr': 5, 'max_trade_loss': 0, 'day_loss': 0, 'halted': 0, 'gap': 0}`

### 依 side

```
       trades  win_rate  net_total  net_per_trade
side                                             
long       18     0.389     1030.0           57.0
short      15     0.333     2108.0          141.0
```

### 依 kind

```
        trades  win_rate  net_total  net_per_trade
kind                                              
big         10     0.300     1112.0          111.0
engulf       9     0.222    -2499.0         -278.0
pin         14     0.500     4525.0          323.0
```

### 依 position

```
          trades  win_rate  net_total  net_per_trade
position                                            
touch         33     0.364     3138.0           95.0
```

### 依 reason

```
        trades  win_rate  net_total  net_per_trade
reason                                            
early        6     0.167     -794.0         -132.0
stop        16     0.000    -8593.0         -537.0
target      11     1.000    12525.0         1139.0
```

### 依 hour

```
      trades  win_rate  net_total  net_per_trade
hour                                            
9         17     0.471     4251.0          250.0
10        11     0.273    -1414.0         -129.0
11         2     0.000    -1009.0         -504.0
12         1     1.000     2344.0         2344.0
13         2     0.000    -1034.0         -517.0
```

### 依 month

```
         trades  win_rate  net_total  net_per_trade
month                                              
2024-12       2     0.000     -720.0         -360.0
2025-01       3     0.333     -239.0          -80.0
2025-02       1     1.000      620.0          620.0
2025-03       2     0.500     1224.0          612.0
2025-04       3     0.667     2328.0          776.0
2025-05       3     0.333      -94.0          -31.0
2025-06       2     0.000    -1076.0         -538.0
2025-07       1     1.000      720.0          720.0
2025-08       4     0.500     1110.0          278.0
2025-09       1     0.000     -670.0         -670.0
2025-10       5     0.200     -498.0         -100.0
2025-11       5     0.200     -766.0         -153.0
2025-12       1     1.000     1199.0         1199.0
```

## 樣本外 2026-01-01 ~ 2026-12-31

```
trades              59.000
win_rate             0.339
net_total         5462.000
net_per_trade       92.576
avg_r               -0.001
profit_factor        1.181
max_drawdown     10693.000
avg_stop_pts        89.475
trade_days          53.000
worst_day        -2144.000
```

被篩掉的訊號:`{'min_stop': 7, 'max_stop_atr': 3, 'max_trade_loss': 19, 'day_loss': 0, 'halted': 0, 'gap': 0}`

### 依 side

```
       trades  win_rate  net_total  net_per_trade
side                                             
long       37     0.243    -5824.0         -157.0
short      22     0.500    11286.0          513.0
```

### 依 kind

```
        trades  win_rate  net_total  net_per_trade
kind                                              
big          8     0.250    -1588.0         -198.0
engulf      13     0.385     2099.0          161.0
pin         38     0.342     4951.0          130.0
```

### 依 position

```
          trades  win_rate  net_total  net_per_trade
position                                            
touch         59     0.339     5462.0           93.0
```

### 依 reason

```
        trades  win_rate  net_total  net_per_trade
reason                                            
early        9     0.222     -454.0          -50.0
stop        31     0.000   -28386.0         -916.0
target      18     1.000    34388.0         1910.0
time         1     0.000      -86.0          -86.0
```

### 依 hour

```
      trades  win_rate  net_total  net_per_trade
hour                                            
9         15     0.333    -1227.0          -82.0
10        28     0.286    -3641.0         -130.0
11         7     0.143      154.0           22.0
12         8     0.625     8544.0         1068.0
13         1     1.000     1632.0         1632.0
```

### 依 month

```
         trades  win_rate  net_total  net_per_trade
month                                              
2026-01       8     0.250    -1646.0         -206.0
2026-02       1     0.000     -834.0         -834.0
2026-03       7     0.286    -2723.0         -389.0
2026-04       9     0.222    -1672.0         -186.0
2026-05       5     0.400     1894.0          379.0
2026-06       4     0.750     5228.0         1307.0
2026-07       6     0.667     5916.0          986.0
2026-08       5     0.000    -4580.0         -916.0
2026-09       3     0.000    -2886.0         -962.0
2026-10       7     0.286      309.0           44.0
2026-11       4     0.750     6456.0         1614.0
```
