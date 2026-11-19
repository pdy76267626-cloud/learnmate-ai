// 다시 풀 때 보기 순서를 바꿔 보여주기 위한 도구.
// 서버는 항상 원래 보기 번호로 채점하므로, 화면에 보이는 순서(order)만 따로 관리한다.
// order[화면에서의 위치] = 원래 보기 번호

export type Order = number[];

export function identityOrder(n: number): Order {
  return Array.from({ length: n }, (_, i) => i);
}

/** 무작위 순서. 보기가 2개 이상이면 원래 순서와 같게 나오지 않도록 다시 뽑는다. */
export function randomOrder(n: number): Order {
  const a = identityOrder(n);
  if (n < 2) return a;
  do {
    for (let i = n - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
  } while (a.every((v, i) => v === i));
  return a;
}

export function randomOrders(questions: { id: string; n: number }[]): Record<string, Order> {
  const out: Record<string, Order> = {};
  for (const q of questions) out[q.id] = randomOrder(q.n);
  return out;
}

type Scored = { options: string[]; correct_answer: number; selected: number };

/** 채점 결과를 사용자가 본 보기 순서로 바꿔 보여주기 위해 보기와 번호를 함께 재배열한다. */
export function remapResultItem<T extends Scored>(item: T, order: Order | undefined): T {
  if (!order || order.length !== item.options.length) return item;
  return {
    ...item,
    options: order.map((k) => item.options[k]),
    correct_answer: order.indexOf(item.correct_answer),
    selected: order.indexOf(item.selected),
  };
}
