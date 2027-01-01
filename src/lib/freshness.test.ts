import {test} from 'node:test';
import assert from 'node:assert/strict';
import {acceptedRaceRecord} from './ranking.ts';
import {isLiveRace,localTimeFallback} from './freshness.ts';
test('live race expires at 24 hours and excludes unknown or future times',()=>{
 const now=Date.parse('2026-10-09T12:00:00Z');
 assert(isLiveRace('2026-10-08T12:00:01Z',now));
 for(const value of ['2026-10-08T12:00:00Z','2026-10-09T12:00:01Z','invalid',undefined])assert(!isLiveRace(value,now));
});
test('freshness uses a minute-resolution PT fallback and preserves date-only precision',()=>{
 // A fixed clock: with the real one, this test failed from 2027-01-01 00:00 UTC and would have stopped the hourly refresh.
 const now=new Date('2026-12-31T12:00:00Z');
 assert.equal(localTimeFallback('2026-10-09',now),'Oct 9');
 assert.equal(localTimeFallback('2026-10-09T12:30:45+02:00',now),'Oct 9, 3:30 AM PT');
 // A date from another year shows its year.
 assert.equal(localTimeFallback('2026-10-09',new Date('2027-01-01T00:00:00Z')),'Oct 9, 2026');
 assert.equal(localTimeFallback('2015-10-17T19:13:00+03:00',now),'Oct 17, 2015, 9:13 AM PT');
 assert.equal(localTimeFallback('2016-05-15',now),'May 15, 2016');
 // At 1 AM UTC on January 1 it is still December 31 in the text, so the text needs the year later in January.
 assert.equal(localTimeFallback('2027-01-01T01:00:00Z',new Date('2027-01-01T02:00:00Z')),'Dec 31, 5:00 PM PT');
 assert.equal(localTimeFallback('2027-01-01T01:00:00Z',new Date('2027-01-02T12:00:00Z')),'Dec 31, 2026, 5:00 PM PT');
});

test('selected main-branch checkpoints can rank without a merged PR',()=>{
 assert(acceptedRaceRecord({eligible:true,upstreamStatus:'not-applicable',upstreamSelected:true}));
 assert(!acceptedRaceRecord({eligible:true,upstreamStatus:'not-applicable'}));
 assert(!acceptedRaceRecord({eligible:false,upstreamStatus:'merged',upstreamSelected:true}));
 assert(!acceptedRaceRecord({eligible:true,upstreamStatus:'open'}));
 assert(!acceptedRaceRecord({eligible:true,upstreamStatus:'open',upstreamSelected:true}));
});
