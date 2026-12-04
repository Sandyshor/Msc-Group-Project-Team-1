import { useState } from 'react'
import { Link } from 'react-router-dom'
import './HomeHero.css'

export default function HomeHero({ onStartTour }) {
  const [tourPromptVisible, setTourPromptVisible] = useState(true)
  const [buddyVisible, setBuddyVisible] = useState(true)

  function startTour() {
    setTourPromptVisible(false)
    setBuddyVisible(false)
    onStartTour?.()
  }

  return (
    <section className="hm-hero" aria-labelledby="hm-title" data-site-tour="home">
      <div className="hm-door-background" aria-hidden="true" />
      <div className="hm-copy">
        <p className="hm-kicker">YOUR STUDENT GUIDE TO DUBLIN</p>
        <h1 id="hm-title">
          <span>Every new beginning opens a door.</span>
          <span>Let's find the one that leads you home in Dublin.</span>
        </h1>
        <p className="hm-lead hm-lead-long">
          Moving to Dublin for university? Discover the neighbourhood that suits your campus, budget and everyday lifestyle — even if you've never been to Dublin before.
        </p>
        {/* phones show this one-line version instead (mobile.css) */}
        <p className="hm-lead hm-lead-short">Find the Dublin neighbourhood that fits your campus and budget.</p>
        <div className="hm-cta">
          <Link className="hm-btn hm-btn-primary" to="/questionnaire">
            Find my neighbourhood <span aria-hidden="true">→</span>
          </Link>
        </div>
      </div>

      {buddyVisible && (
        <div className="hm-buddy">
          {tourPromptVisible && (
            <div id="hm-buddy-bubble" className="hm-buddy-bubble">
              <span>Take the tour on Find My Dublin?</span>
              <div className="hm-buddy-actions">
                <button type="button" className="hm-buddy-yes" onClick={startTour}>Yes</button>
                <button type="button" className="hm-buddy-skip" onClick={() => setTourPromptVisible(false)}>Skip tour</button>
              </div>
            </div>
          )}
          <svg className="hm-buddy-doll" viewBox="0 0 100 130" role="img" aria-label="Your Dublin buddy">
            <ellipse cx="50" cy="123" rx="24" ry="5" fill="rgba(23,63,50,.14)" />
            <g className="hm-buddy-legs">
              <path className="hm-buddy-leg hm-buddy-leg-back" d="M39 78 34 103 25 116" fill="none" stroke="#173f32" strokeWidth="6" strokeLinecap="round" />
              <path className="hm-buddy-leg hm-buddy-leg-front" d="M56 78 61 103 70 116" fill="none" stroke="#173f32" strokeWidth="6" strokeLinecap="round" />
            </g>
            <path d="M38 43 29 49 22 61M59 43 69 50 74 59" fill="none" stroke="#245b48" strokeWidth="8" strokeLinecap="round" />
            <path d="M37 42Q49 36 61 42L67 80H31Z" fill="#dff27f" stroke="#173f32" strokeWidth="2" />
            <path d="M40 43 49 54 58 43" fill="none" stroke="#173f32" strokeWidth="2" />
            <path d="M22 61 20 68M74 59 78 66" fill="none" stroke="#efbd91" strokeWidth="6" strokeLinecap="round" />
            <circle cx="49" cy="25" r="16" fill="#efbd91" />
            <path d="M33 25Q32 8 48 7 65 7 66 24 60 18 54 17 45 24 33 25Z" fill="#3c3028" />
            <circle cx="44" cy="27" r="1.4" fill="#3c3028" /><circle cx="55" cy="27" r="1.4" fill="#3c3028" />
            <path d="M45 34Q50 38 55 34" fill="none" stroke="#9e5948" strokeWidth="1.8" strokeLinecap="round" />
            <path d="M35 116 25 116M70 116 79 116" fill="none" stroke="#173f32" strokeWidth="5" strokeLinecap="round" />
          </svg>
        </div>
      )}
    </section>
  )
}
