const assert = require('node:assert/strict');
const test = require('node:test');
const { getViewportForBounds } = require('reactflow');
const { loadTS } = require('./load-ts.cjs');
const edges = require('./fixtures/hybrid-cycle-edges.json');
const { layoutGraph, feedbackPath, GRAPH_NODE_WIDTH, GRAPH_NODE_HEIGHT, GRAPH_FIT_VIEW_OPTIONS } =
  loadTS('src/pages/TestQuery/graph.ts');

const byId = (graph) => Object.fromEntries(graph.nodes.map((node) => [node.id, node]));
const noOverlap = (graph) =>
  graph.nodes.forEach((a, index) =>
    graph.nodes.slice(index + 1).forEach((b) => {
      assert.ok(
        a.position.x + GRAPH_NODE_WIDTH <= b.position.x ||
          b.position.x + GRAPH_NODE_WIDTH <= a.position.x ||
          a.position.y + GRAPH_NODE_HEIGHT <= b.position.y ||
          b.position.y + GRAPH_NODE_HEIGHT <= a.position.y,
        `${a.id} and ${b.id} must not overlap`,
      );
    }),
  );

test('hybrid SCC preserves forward branch/merge layers and routes only the returning edge as feedback', () => {
  const graph = layoutGraph(edges),
    nodes = byId(graph);
  assert.equal(graph.nodes.length, 8);
  assert.equal(graph.edges.length, 9);
  assert.deepEqual(
    graph.edges.filter((edge) => edge.isFeedback).map((edge) => [edge.source, edge.target]),
    [['critic', 'router']],
  );
  assert.equal(graph.edges.filter((edge) => edge.isCycle).length, 7);
  const stages = ['starter', 'router', 'keyword', 'merge', 'draft', 'critic', 'final'];
  stages
    .slice(1)
    .forEach((id, index) => assert.ok(nodes[id].position.y >= nodes[stages[index]].position.y + GRAPH_NODE_HEIGHT));
  assert.equal(nodes.keyword.position.y, nodes.graph_search.position.y);
  graph.edges
    .filter((edge) => !edge.isFeedback)
    .forEach((edge) => assert.ok(nodes[edge.source].position.y < nodes[edge.target].position.y));
  noOverlap(graph);
});

test('layout is deterministic for reordered declarations, independent nodes and multiple cycles', () => {
  const pairs = [
    ...edges,
    ['other-entry', 'a'],
    ['a', 'b'],
    ['b', 'c'],
    ['c', 'a'],
    ['b', 'b'],
    ['x', 'y'],
    ['x', 'z'],
    ['y', 'z'],
  ];
  const graph = layoutGraph(pairs, ['독립 모듈', '자가 순환']);
  const reversed = layoutGraph([...pairs].reverse(), ['자가 순환', '독립 모듈']);
  assert.deepEqual(graph.nodes, reversed.nodes);
  assert.deepEqual(graph.bounds, reversed.bounds);
  const feedback = (result) =>
    result.edges
      .filter((edge) => edge.isFeedback)
      .map((edge) => `${edge.source}:${edge.target}`)
      .sort();
  assert.deepEqual(feedback(graph), feedback(reversed));
  assert.ok(graph.edges.some((edge) => edge.source === 'b' && edge.target === 'b' && edge.isFeedback && edge.isCycle));
  assert.ok(
    graph.edges
      .filter((edge) => ['x', 'y', 'z'].includes(edge.source))
      .every((edge) => !edge.isCycle && !edge.isFeedback),
  );
  noOverlap(graph);
  const duplicate = layoutGraph([
    ['a', 'b'],
    ['a', 'b'],
  ]);
  assert.equal(duplicate.edges.length, 2, 'every declared edge is retained with a unique ReactFlow ID');
  assert.equal(new Set(duplicate.edges.map((edge) => edge.id)).size, 2);
});

test('the complete graph, returning curves and self loops fit desktop and narrow ReactFlow viewports', () => {
  const complex = Array.from({ length: 12 }, (_, index) => [
    [`분기-${index}`, '병합'],
    ['시작', `분기-${index}`],
  ]).flat();
  const fixtures = [
    layoutGraph(edges),
    layoutGraph([...complex, ['병합', '검증'], ['검증', '시작'], ['검증', '완료']], ['독립']),
    layoutGraph([['긴 한글 모듈 이름'.repeat(8), '긴 한글 모듈 이름'.repeat(8)]]),
    layoutGraph([], ['only']),
  ];
  for (const graph of fixtures) {
    noOverlap(graph);
    const nodes = byId(graph);
    for (const [width, height] of [
      [1100, 560],
      [710, 552],
      [288, 440],
    ]) {
      const viewport = getViewportForBounds(
        graph.bounds,
        width,
        height,
        GRAPH_FIT_VIEW_OPTIONS.minZoom,
        GRAPH_FIT_VIEW_OPTIONS.maxZoom,
        GRAPH_FIT_VIEW_OPTIONS.padding,
      );
      const inside = (x, y) => {
        assert.ok(x * viewport.zoom + viewport.x >= -0.001 && x * viewport.zoom + viewport.x <= width + 0.001);
        assert.ok(y * viewport.zoom + viewport.y >= -0.001 && y * viewport.zoom + viewport.y <= height + 0.001);
      };
      graph.nodes.forEach((node) => {
        inside(node.position.x, node.position.y);
        inside(node.position.x + GRAPH_NODE_WIDTH, node.position.y + GRAPH_NODE_HEIGHT);
      });
      graph.edges
        .filter((edge) => edge.isFeedback)
        .forEach((edge) => {
          const source = nodes[edge.source].position,
            target = nodes[edge.target].position;
          const route = feedbackPath(
            source.x,
            source.y + GRAPH_NODE_HEIGHT * 0.62,
            target.x,
            target.y + GRAPH_NODE_HEIGHT * 0.38,
            edge.laneX,
          );
          inside(edge.laneX, source.y + GRAPH_NODE_HEIGHT * 0.62);
          inside(edge.laneX, target.y + GRAPH_NODE_HEIGHT * 0.38);
          inside(route.labelX - 34, route.labelY - 10);
          inside(route.labelX + 34, route.labelY + 10);
        });
    }
  }
});
