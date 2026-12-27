def table(side, seed):
    return [[(row * seed + col) % 10 for col in range(1, side + 1)]
            for row in range(1, side + 1)]

def multiply(a, b):
    columns = list(zip(*b))
    return [[sum(x * y for x, y in zip(row, column))
             for column in columns] for row in a]

c = multiply(table(400, 3), table(400, 7))
print(sum(sum(row) for row in c))
