const $ = (id) => document.getElementById(id);
const topic = $('topic');
const region = $('region');
const status = $('status');
const digest = $('stories');
const more = $('more');
const PAGE = 18;
let shown = PAGE;
let current;

function make(tag, text, className) {
  const el = document.createElement(tag);
  if (text) el.textContent = text;
  if (className) el.className = className;
  return el;
}

function sourceLink(story, label) {
  const link = make('a', label);
  const url = new URL(story.url);
  if (url.protocol !== 'https:') throw new Error('Story source must use HTTPS');
  link.href = url.href;
  return link;
}

function setOptions(select, options) {
  const saved = select.value;
  select.replaceChildren(select.options[0]);
  for (const name of options.sort()) select.add(new Option(name, name));
  if (options.includes(saved)) select.value = saved;
}

function renderFeatured() {
  // An editor pick leads while it is fresh; otherwise the lead rotates daily.
  const newest = Date.parse(current.stories[0]?.date);
  const day = Math.floor(Date.now() / 864e5);
  const story = current.stories.find((entry) => entry.curated && newest - Date.parse(entry.date) <= 3 * 864e5)
    || current.stories[day % Math.min(6, current.stories.length)];
  const feature = $('featured');
  feature.replaceChildren();
  if (!story) return;
  feature.append(make('p', 'FEATURED / ' + story.topic.toUpperCase(), 'eyebrow'),
    make('h2', story.title), make('p', story.note || story.source), sourceLink(story, 'Read the original ↗'));
}

function renderStories() {
  const matches = current.stories.filter((story) =>
    (!topic.value || story.topic === topic.value) && (!region.value || story.region === region.value));
  status.textContent = matches.length
    ? matches.length + (matches.length === 1 ? ' story' : ' stories')
    : 'No stories match both filters. Try a different topic or region.';
  digest.replaceChildren();
  more.hidden = matches.length <= shown;
  for (const story of matches.slice(0, shown)) {
    const card = make('article', '', 'card');
    card.id = 'story-' + story.id;
    const tags = [story.region, story.topic, ...(story.curated ? ['Editor pick'] : [])];
    const actions = make('div', '', 'actions');
    const share = make('button', 'Copy link');
    share.type = 'button';
    share.setAttribute('aria-label', 'Copy link to ' + story.title);
    share.addEventListener('click', async () => {
      const deepLink = new URL('s/' + story.id + '/', new URL('./', location.href));
      try {
        await navigator.clipboard.writeText(deepLink.href);
        status.textContent = 'Story link copied.';
      } catch {
        location.href = deepLink.href;
      }
    });
    const heading = make('h3');
    const open = make('a', story.title);
    open.href = 's/' + story.id + '/';
    heading.append(open);
    actions.append(sourceLink(story, story.source + ' ↗'), share);
    card.append(make('p', tags.join(' / '), 'eyebrow'), heading,
      make('p', new Intl.DateTimeFormat('en', {dateStyle:'medium',timeZone:'UTC'})
        .format(new Date(story.date + 'T00:00:00Z')), 'small'), actions);
    digest.append(card);
  }
}

async function load() {
  $('reload').disabled = true;
  try {
    const response = await fetch('stories.json', {cache:'no-cache'});
    if (!response.ok) throw new Error('Edition unavailable');
    const data = await response.json();
    if (!Array.isArray(data.stories) || !data.stories.length) throw new Error('Edition empty');
    current = data;
    $('freshness').textContent = 'Last checked ' + new Intl.DateTimeFormat('en', {
      dateStyle:'medium', timeZone:'UTC'
    }).format(new Date(current.updated)) + ' UTC · ' + current.available.length + '/' + current.sourceCount + ' feeds reached';
    setOptions(topic, [...new Set(current.stories.map((story) => story.topic))]);
    setOptions(region, [...new Set(current.stories.map((story) => story.region))]);
    renderFeatured();
    renderStories();
    if (location.hash.startsWith('#story-')) { shown = Infinity; renderStories(); }
    if (location.hash.startsWith('#story-')) $(location.hash.slice(1))?.scrollIntoView();
  } catch {
    status.textContent = current ? 'Could not check for updates. The current edition remains visible.'
      : 'The edition could not load. Use Check for updates to try again.';
  } finally {
    $('reload').disabled = false;
  }
}
for (const select of [topic, region]) select.addEventListener('change', () => { shown = PAGE; renderStories(); });
more.addEventListener('click', () => {
  const next = shown;
  shown += PAGE;
  renderStories();
  digest.children[next]?.querySelector('a').focus();
});
$('reload').addEventListener('click', load);
load();
