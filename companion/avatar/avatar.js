// One timer owns the current pose. Changing pose cancels its blink or speech frame.
function createAvatar(image, frameUrl = name => 'avatar/' + name + '.webp') {
  const assets = {};
  const neutral = ['eye_open', 'half_close', 'eye_close'];
  const stems = { observant: 'observent', happy: 'happy', serious: 'serious' };
  const names = [...neutral, ...Object.values(stems).flatMap(stem =>
    ['closed', 'open'].map(mouth => stem + '_mouth_' + mouth))];
  for (const name of names) {
    const frame = new Image();
    frame.src = frameUrl(name);
    assets[name] = frame;
  }
  let timer, bounce, pose, speaking = false;
  const between = (min, max) => min + Math.random() * (max - min);
  function draw(name) { image.src = assets[name].src; }
  function blink(double = false) {
    draw(neutral[1]);
    timer = setTimeout(() => {
      draw(neutral[2]);
      timer = setTimeout(() => {
        draw(neutral[1]);
        timer = setTimeout(() => {
          draw(neutral[0]);
          if (!double && Math.random() < 0.14) {
            timer = setTimeout(() => blink(true), 140);
          } else scheduleBlink();
        }, 40);
      }, 70);
    }, 40);
  }
  function scheduleBlink() { timer = setTimeout(blink, between(3000, 6000)); }
  function mouth(open) {
    draw(stems[pose] + '_mouth_' + (open ? 'open' : 'closed'));
    if (speaking) timer = setTimeout(() => mouth(!open), between(120, 180));
  }
  function react() {
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    bounce?.cancel();
    bounce = image.parentElement.animate(
      [{transform:'translateY(0)'}, {transform:'translateY(-2px)'}, {transform:'translateY(0)'}],
      {duration:150, easing:'ease-in-out'});
  }
  function set(next, talking = false) {
    if (next !== 'neutral' && !Object.hasOwn(stems, next)) return;
    talking = Boolean(talking && next !== 'neutral');
    if (next === pose && talking === speaking) return;
    clearTimeout(timer);
    if (pose && next !== pose) react();
    pose = next;
    speaking = talking;
    image.dataset.pose = pose;
    if (pose === 'neutral') {
      draw(neutral[0]);
      scheduleBlink();
    } else mouth(talking);
  }
  set('neutral');
  function sleep() { clearTimeout(timer); pose = "sleep"; speaking = false; draw(neutral[2]); }
  return { set, react, sleep };
}
