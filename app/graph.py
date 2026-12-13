import heapq


def shortest_path(graph, source, destination):
    distances = {source: 0}
    came_from = {}
    queue = [(0, source)]

    while queue:
        distance, node = heapq.heappop(queue)

        if distance > distances[node]:
            continue

        if node == destination:
            return distance, build_path(came_from, source, destination)

        for neighbour, weight in graph.get(node, []):
            new_distance = distance + weight
            if neighbour not in distances or new_distance < distances[neighbour]:
                distances[neighbour] = new_distance
                came_from[neighbour] = node
                heapq.heappush(queue, (new_distance, neighbour))

    return None


def build_path(came_from, source, destination):
    """Walk backwards from the destination to the source, then reverse."""
    path = [destination]
    while path[-1] != source:
        path.append(came_from[path[-1]])
    path.reverse()
    return path
