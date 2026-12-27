def primes(top):
    prime = []
    for i in range(top + 1):
        prime.append(True)
    count = 0
    for i in range(2, top + 1):
        if prime[i]:
            count += 1
            for m in range(i + i, top + 1, i):
                prime[m] = False
    return count

print(primes(3000000))
