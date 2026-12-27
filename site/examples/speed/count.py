def counted(times):
    counts = {}
    for i in range(1, times + 1):
        key = "key" + str(i * 7919 % 5003)
        counts[key] = counts.get(key, 0) + 1
    return counts

counts = counted(1000000)
print(len(counts))
print(counts.get("key42", 0))
