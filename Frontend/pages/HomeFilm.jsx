import { useEffect, useRef, useState } from 'react'
import './HomeFilm.css'

const FILM = '/video/dublin-intro.mp4' // Frontend/public/video/
const POSTER = '/images/film/poster-liffey.jpg'

const ICONS = {
  play: 'M8 5.5v13l11-6.5-11-6.5Z',
}

function Icon({ name, filled = false }) {
  return (
    <svg
      className="hf-icon"
      viewBox="0 0 24 24"
      aria-hidden="true"
      fill={filled ? 'currentColor' : 'none'}
      stroke={filled ? 'none' : 'currentColor'}
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={ICONS[name]} />
    </svg>
  )
}

function formatDuration(seconds) {
  if (!Number.isFinite(seconds)) return ''
  const total = Math.floor(seconds)
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`
}

export default function HomeFilm() {
  const video = useRef(null)
  const [playing, setPlaying] = useState(false)
  const [duration, setDuration] = useState('')
  const [videoError, setVideoError] = useState('')

  const play = (fromStart = false) => {
    const player = video.current
    if (!player) return

    setVideoError('')
    if (fromStart && player.readyState > 0) player.currentTime = 0

    const playback = player.play()
    playback?.catch(() => {
      if (player.error) setVideoError('The Dublin introduction could not be loaded. Please try again later.')
    })
  }

  useEffect(() => {
    const onPlay = () => play(true)
    window.addEventListener('hf-play', onPlay)
    return () => window.removeEventListener('hf-play', onPlay)
  }, [])

  return (
    <section className="hf" id="explore-dublin" data-site-tour="home-film" aria-labelledby="hf-title">
      <div className="hf-inner">
        <div className="hf-copy">
          <p className="hf-kicker">A SHORT INTRODUCTION</p>
          <h2 id="hf-title">Get to know Dublin, one neighbourhood at a time.</h2>
          <p className="hf-lead">
            See how Dublin is divided into postal districts, where they are located, what individual areas are known for, and discover places across County Dublin beyond D1–D24.
          </p>

        </div>

        <div className="hf-stage">
          <div className="hf-frame">
            <video
              ref={video}
              className="hf-video"
              poster={POSTER}
              controls
              muted={false}
              playsInline
              preload="metadata"
              onLoadedMetadata={(event) => setDuration(formatDuration(event.currentTarget.duration))}
              onPlay={() => { setPlaying(true); setVideoError('') }}
              onPause={() => setPlaying(false)}
              onError={() => setVideoError('The Dublin introduction could not be loaded. Please try again later.')}
            >
              <source src={FILM} type="video/mp4" />
              Your browser does not support MP4 video. Please try a modern browser to watch the Dublin introduction.
            </video>
            {!playing && (
              <button
                type="button"
                className="hf-overlay"
                onClick={() => play()}
                aria-label="Play the Dublin introduction"
              >
                <span className="hf-play"><Icon name="play" filled /></span>
              </button>
            )}
          </div>
          <div className="hf-video-meta">
            <span>DUBLIN INTRODUCTION</span>
            {duration && <span>{duration}</span>}
          </div>
          {videoError && <p className="hf-video-error" role="status">{videoError}</p>}
        </div>
      </div>
    </section>
  )
}
