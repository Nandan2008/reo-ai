import { describe, expect, it } from 'vitest';
import { toastFor } from './Mini';

describe('mini bar answer card', () => {
  it('turns a finished website into "Your website is ready" with its folder', () => {
    const c = toastFor('a', "Your website is ready and open in your browser. It's saved at C:\\Users\\me\\Documents\\Reo Sites\\enzo-ferrari\\index.html.");
    expect(c.title).toBe('Your website is ready');
    expect(c.folder).toBe('C:\\Users\\me\\Documents\\Reo Sites\\enzo-ferrari\\index.html');
  });
  it('shows a short reply as it is, and shortens a long one', () => {
    expect(toastFor('b', '18% of 3,500 is 630.').text).toBe('18% of 3,500 is 630.');
    const long = toastFor('c', 'word '.repeat(80));
    expect(long.text.length).toBeLessThanOrEqual(180);
    expect(long.folder).toBeNull();
  });
  it('marks errors', () => expect(toastFor('d', 'The brain is offline.', true).title).toBe('Something went wrong'));
});

import { findSite, withoutSitePath } from './text';

describe('website card', () => {
  const reply = "Done. Your site is open in Chrome. It's saved at C:\\Users\\me\\Documents\\Reo Sites\\enzo-ferrari-2\\index.html.";
  it('finds the page and names it from its folder', () => {
    const site = findSite(reply);
    expect(site?.path).toBe('C:\\Users\\me\\Documents\\Reo Sites\\enzo-ferrari-2\\index.html');
    expect(site?.title).toBe('Enzo Ferrari');
  });
  it('drops the sentence with the path, since the card shows it', () => expect(withoutSitePath(reply)).toBe('Done. Your site is open in Chrome.'));
  it('leaves other replies alone', () => { expect(findSite('18% of 3,500 is 630.')).toBeNull(); expect(withoutSitePath('Hi.')).toBe('Hi.'); });
});
