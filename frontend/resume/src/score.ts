export function scoreBand(score: number) {
  if (score >= 80) return {color: "score-green", label: "良好"};
  if (score >= 60) return {color: "score-yellow", label: "可改进"};
  return {color: "score-red", label: "优先改进"};
}
