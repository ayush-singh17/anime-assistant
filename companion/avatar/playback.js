// Connect an existing TTS audio element once, before play(). The caller owns playback.
function attachAvatarAudio(avatar, audio, getPose) {
  const controller = new AbortController();
  const listen = (name, fn) => audio.addEventListener(name, fn, {signal:controller.signal});
  const talking = () => avatar.set(getPose(), true);
  const resting = () => avatar.set('neutral');
  listen('playing', talking);
  for (const event of ['waiting', 'seeking', 'pause', 'ended', 'emptied', 'error']) listen(event, resting);
  if (!audio.paused && audio.readyState >= 3) talking();
  return () => { controller.abort(); resting(); };
}
