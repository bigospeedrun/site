import {problems, dataUpdatedAt, boardRecords} from '../lib/data';
import {createKnowledge} from '../lib/chat-knowledge';
import {withHistory} from '../lib/chat-history';
import otherBounds from '../lib/other-bounds-data';
const ssspBoard = (import.meta.glob('../data/directed-sssp.json', {eager: true, import: 'default'}) as Record<string, unknown>)['../data/directed-sssp.json'];
export const prerender = true;
export function GET() {
  return Response.json(withHistory(createKnowledge(problems, dataUpdatedAt, boardRecords, otherBounds), problems, boardRecords, otherBounds, ssspBoard));
}
