<script setup lang="ts">
defineProps<{ variant: "auth" | "chat" | "admin" }>();
</script>

<template>
  <div
    class="scenery-backdrop"
    :class="`scenery-backdrop--${variant}`"
    aria-hidden="true"
  >
    <span class="scenery-sky"></span>
    <span class="scenery-sun"></span>
    <span class="scenery-cloud scenery-cloud--one"></span>
    <span class="scenery-cloud scenery-cloud--two"></span>
    <span class="scenery-hill scenery-hill--far"></span>
    <span class="scenery-hill scenery-hill--near"></span>
    <span class="scenery-meadow"></span>
    <span class="scenery-stream"></span>
    <span class="scenery-flower scenery-flower--one"></span>
    <span class="scenery-flower scenery-flower--two"></span>
  </div>
</template>

<style scoped>
.scenery-backdrop {
  position: fixed;
  z-index: -1;
  inset: 0;
  overflow: hidden;
  pointer-events: none;
  background:
    linear-gradient(
      180deg,
      color-mix(in srgb, var(--sky) 62%, var(--cream)) 0%,
      color-mix(in srgb, var(--cream) 82%, transparent) 54%,
      var(--bg) 100%
    );
}

.scenery-sky,
.scenery-sun,
.scenery-cloud,
.scenery-hill,
.scenery-meadow,
.scenery-stream,
.scenery-flower {
  position: absolute;
  display: block;
}

.scenery-sky {
  inset: 0;
  opacity: 0.5;
  background:
    radial-gradient(
      circle at 70% 18%,
      color-mix(in srgb, var(--sun) 20%, transparent),
      transparent 24%
    ),
    radial-gradient(
      circle at 14% 24%,
      color-mix(in srgb, var(--sky) 66%, transparent),
      transparent 28%
    );
}

.scenery-sun {
  top: 8%;
  left: 9%;
  width: clamp(72px, 9vw, 138px);
  aspect-ratio: 1;
  border-radius: 50%;
  background: color-mix(in srgb, var(--sun) 78%, #fff);
  box-shadow:
    0 0 0 18px color-mix(in srgb, var(--sun) 9%, transparent),
    0 0 70px color-mix(in srgb, var(--sun) 34%, transparent);
  opacity: 0.85;
}

.scenery-cloud {
  width: 190px;
  height: 45px;
  border-radius: var(--radius-pill);
  background: color-mix(in srgb, #fff 72%, var(--sky));
  filter: blur(1px);
  opacity: 0.56;
  animation: cloud-drift 34s ease-in-out infinite alternate;
}

.scenery-cloud::before,
.scenery-cloud::after {
  position: absolute;
  content: "";
  border-radius: 50%;
  background: inherit;
}

.scenery-cloud::before {
  width: 82px;
  height: 82px;
  left: 31px;
  bottom: 8px;
}

.scenery-cloud::after {
  width: 104px;
  height: 104px;
  right: 24px;
  bottom: 3px;
}

.scenery-cloud--one {
  top: 15%;
  right: 13%;
}

.scenery-cloud--two {
  top: 27%;
  left: 23%;
  scale: 0.7;
  animation-delay: -12s;
}

.scenery-hill {
  border-radius: 50% 50% 0 0;
  transform-origin: center bottom;
}

.scenery-hill--far {
  width: 86vw;
  height: 42vh;
  right: -18vw;
  bottom: -16vh;
  background: color-mix(in srgb, var(--meadow) 48%, var(--sky));
  opacity: 0.42;
}

.scenery-hill--near {
  width: 105vw;
  height: 46vh;
  left: -24vw;
  bottom: -25vh;
  background: color-mix(in srgb, var(--meadow) 74%, var(--bg));
  opacity: 0.6;
}

.scenery-meadow {
  right: -20vw;
  bottom: -15vh;
  left: -20vw;
  height: 30vh;
  border-radius: 50% 50% 0 0;
  background: color-mix(in srgb, var(--meadow) 46%, var(--bg));
  opacity: 0.55;
}

.scenery-stream {
  right: 21%;
  bottom: -16vh;
  width: 14vw;
  height: 45vh;
  border-radius: 70% 30% 0 0;
  background: linear-gradient(
    180deg,
    transparent,
    color-mix(in srgb, var(--sky) 66%, transparent)
  );
  rotate: -8deg;
  opacity: 0.5;
}

.scenery-flower {
  width: 9px;
  aspect-ratio: 1;
  border-radius: 50%;
  background: var(--blossom);
  box-shadow:
    12px 8px 0 color-mix(in srgb, var(--sun) 75%, #fff),
    -10px 14px 0 color-mix(in srgb, var(--blossom) 72%, #fff),
    18px -10px 0 color-mix(in srgb, var(--sun) 65%, #fff);
  opacity: 0.72;
}

.scenery-flower--one {
  left: 18%;
  bottom: 12%;
}

.scenery-flower--two {
  right: 17%;
  bottom: 20%;
  scale: 0.75;
}

.scenery-backdrop--chat {
  opacity: 0.48;
}

.scenery-backdrop--admin {
  opacity: 0.34;
}

:global(:root[data-theme="dark"]) .scenery-backdrop {
  background:
    linear-gradient(
      180deg,
      color-mix(in srgb, var(--sky) 46%, var(--bg)) 0%,
      var(--bg) 68%
    );
}

:global(:root[data-theme="dark"]) .scenery-cloud {
  background: color-mix(in srgb, var(--cream) 34%, var(--surface));
  opacity: 0.18;
}

:global(:root[data-theme="dark"]) .scenery-sun {
  background: color-mix(in srgb, var(--sun) 62%, var(--surface));
  box-shadow:
    0 0 0 18px color-mix(in srgb, var(--sun) 7%, transparent),
    0 0 70px color-mix(in srgb, var(--sun) 15%, transparent);
}

@keyframes cloud-drift {
  from {
    transform: translateX(-12px);
  }
  to {
    transform: translateX(22px);
  }
}

@media (prefers-reduced-motion: reduce) {
  .scenery-cloud {
    animation: none;
  }
}
</style>
