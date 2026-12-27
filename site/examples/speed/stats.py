import statistics

values = [i * 7919 % 100003 for i in range(1, 1000001)]
print(int(statistics.fmean(values)))
print(int(statistics.median(values)))
print(int(statistics.pstdev(values)))
