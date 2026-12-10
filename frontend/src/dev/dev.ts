import { MockFamilyLocatorAdapter } from '@/dev/mockAdapter';
import { XlabFamilyLocatorPanel } from '@/panel';

const panel = new XlabFamilyLocatorPanel();
panel.adapter = new MockFamilyLocatorAdapter();
panel.narrow = window.matchMedia('(max-width: 900px)').matches;
document.body.append(panel);

const media = window.matchMedia('(max-width: 900px)');
media.addEventListener('change', () => {
  panel.narrow = media.matches;
});
