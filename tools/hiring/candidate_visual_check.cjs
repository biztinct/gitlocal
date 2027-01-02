// Call with a signed-in Playwright Chrome page on a demo candidate form.
// expectedHistory is the visible list of [heading, [[label, value], ...]] pairs.
const assert = require('node:assert/strict');

// Composite text and background through the ancestors, including label opacity.
function textContrast(element) {
    const rgb = color => color.match(/[\d.]+/g).map(Number);
    const over = (top, bottom) => {
        const alpha = top[3] + bottom[3] * (1 - top[3]);
        return [...top.slice(0, 3).map((channel, i) =>
            alpha ? (channel * top[3] + bottom[i] * bottom[3] * (1 - top[3])) / alpha : 0), alpha];
    };
    const rgba = value => {
        const [r, g, b, a = 1] = rgb(value);
        return [r, g, b, a];
    };
    let ink = rgba(getComputedStyle(element).color);
    let paper = [0, 0, 0, 0];
    for (let node = element; node; node = node.parentElement) {
        const css = getComputedStyle(node);
        const bg = rgba(css.backgroundColor);
        ink = over(ink, bg);
        paper = over(paper, bg);
        ink[3] *= Number(css.opacity);
        paper[3] *= Number(css.opacity);
    }
    const luminance = color => over(color, [255, 255, 255, 1]).slice(0, 3)
        .map(v => v / 255).map(v => v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)
        .reduce((total, v, i) => total + v * [0.2126, 0.7152, 0.0722][i], 0);
    const values = [luminance(ink), luminance(paper)].sort((a, b) => a - b);
    return (values[1] + 0.05) / (values[0] + 0.05);
}

async function checkCandidate(page, expectedHistory) {
    const card = page.locator('.phr-field-card');
    const results = [];
    async function openStep(name) {
        await page.locator('.pbgs-step').filter({hasText: name}).click();
        await page.getByRole('heading', {name, exact: true}).waitFor();
        await page.evaluate(() => document.fonts.ready);
        assert.doesNotMatch(await card.innerText(), /\{\s*"[^"]+"\s*:|\[object Object\]|\bundefined\b|\uFFFD|<\/?(?:div|span|p)>/i);
        for (const area of [card, page.locator('.phr-fact-card')]) {
            const fits = await area.evaluate(n => {
                const r = n.getBoundingClientRect();
                return r.left >= 0 && r.right <= innerWidth + 1 && n.scrollWidth <= n.clientWidth + 1;
            });
            assert.ok(fits, name + ' has clipped content');
        }
    }
    for (const width of [1324, 1224, 390]) {
        await page.setViewportSize({width, height: 850});
        await openStep('Source attribution');
        const history = card.locator('.phr-source-history');
        await history.waitFor();
        const actual = await history.locator('section').evaluateAll(sections => sections.map(s => [
            s.querySelector('h2').innerText, [...s.querySelectorAll('dt')].map(dt => [dt.innerText, dt.nextElementSibling.innerText]),
        ]));
        assert.deepEqual(actual, expectedHistory);
        if (!actual.length) assert.equal(await history.innerText(), 'No source history recorded.');

        await openStep('CV and connections');
        const button = card.getByRole('button', {name: 'Extract CV', exact: true});
        const text = button.locator('span').filter({hasText: 'Extract CV'});
        await button.scrollIntoViewIfNeeded();
        await page.mouse.move(0, 0);
        const rest = await text.evaluate(textContrast);
        await button.hover();
        await button.evaluate(n => Promise.all(n.getAnimations().map(a => a.finished)));
        const hover = await text.evaluate(textContrast);
        await page.mouse.move(0, 0);
        await button.focus();
        await page.keyboard.press('Tab');
        await page.keyboard.press('Shift+Tab');
        assert.ok(await button.evaluate(n => n.matches(':focus-visible') &&
            (getComputedStyle(n).outlineStyle !== 'none' || getComputedStyle(n).boxShadow !== 'none')));
        await button.evaluate(n => Promise.all(n.getAnimations().map(a => a.finished)));
        const focus = await text.evaluate(textContrast);
        const labels = card.locator('label.o_form_label:visible');
        const ratios = [];
        for (const label of await labels.all()) ratios.push(await label.evaluate(textContrast));
        assert.ok(ratios.length);
        const label = Math.min(...ratios);
        for (const ratio of [rest, hover, focus, label]) assert.ok(ratio >= 4.5, 'Text contrast ' + ratio.toFixed(2));
        assert.match(await text.evaluate(n => getComputedStyle(n).fontFamily), /Inter/);
        results.push({width, rest, hover, focus, label});
    }
    return results;
}
module.exports = {checkCandidate};
