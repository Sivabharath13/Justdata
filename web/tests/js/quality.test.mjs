// Pure helpers of public/js/quality.js. Run: node --test tests/js/quality.test.mjs
import assert from 'node:assert/strict';
import test from 'node:test';

import { ApiError } from '../../public/js/api.js';
import { decisionBody, errorText, nextPendingCount, outcomeText } from '../../public/js/quality.js';

test('only apply sends an option key', () => {
    assert.deepEqual(decisionBody('apply', 'fill_median'), { decision: 'apply', option: 'fill_median' });
    assert.deepEqual(decisionBody('apply', undefined), { decision: 'apply', option: null });
    assert.deepEqual(decisionBody('dismiss', 'fill_median'), { decision: 'dismiss' });
    assert.deepEqual(decisionBody('reset'), { decision: 'reset' });
});

test('outcome text names the chosen fix', () => {
    const options = [{ key: 'fill_median', label: 'Fill with the median' }];
    assert.equal(outcomeText({ status: 'applied', chosen_option: 'fill_median', options }), 'Applied: Fill with the median');
    assert.equal(outcomeText({ status: 'applied', chosen_option: 'gone', options }), 'Applied: fix');
    assert.equal(outcomeText({ status: 'dismissed', options }), 'Dismissed');
    assert.equal(outcomeText({ status: 'pending', options }), '');
});

test('errors map to fixed messages', () => {
    assert.match(errorText(new ApiError(409, {})), /already updated/);
    assert.match(errorText(new ApiError(422, { message: '<b>raw</b>' })), /offered fixes/);
    assert.match(errorText(new ApiError(429, {})), /Too many/);
    assert.match(errorText(new TypeError('network')), /reach the server/);
});

test('pending count follows the status change', () => {
    assert.equal(nextPendingCount(3, 'pending', 'applied'), 2);
    assert.equal(nextPendingCount(2, 'dismissed', 'pending'), 3);
    assert.equal(nextPendingCount(0, 'pending', 'dismissed'), 0);
});
