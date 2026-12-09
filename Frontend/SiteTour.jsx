import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { useLocation, useNavigate } from 'react-router-dom'
import './SiteTour.css'
import { earn } from './badgeStore'

const steps = [
  {
    path: '/', target: 'find-neighbourhood', title: 'Find your neighbourhood',
    description: 'Tell us your university, budget and what matters to you. Find neighbourhoods that fit your student life.',
  },
  {
    path: '/districts', target: 'districts', title: 'Explore Dublin districts',
    description: 'Browse Dublin districts and compare the places, costs and everyday details that matter when choosing where to live.',
  },
  {
    path: '/campuses', target: 'universities', title: 'Explore universities',
    description: 'Find Dublin universities and colleges, explore their campuses, and see where they are around the city.',
  },
  {
    path: '/attractions', target: 'attractions', title: 'Explore places to visit',
    description: 'Discover Dublin landmarks, parks and cultural places to explore outside the classroom.',
  },
  {
    path: '/', target: 'how-it-works', title: 'How Find My Dublin works',
    description: 'See how your preferences are compared with neighbourhood information to help you find a match.',
  },
  {
    path: '/', target: 'home-film', title: 'Dublin introduction video',
    description: 'Watch a short introduction to Dublin and get a feel for the city before you explore its districts.',
  },
  {
    path: '/', target: 'faq', title: 'Questions new students always ask',
    description: 'Find clear answers to common questions about living, studying and settling into Dublin.',
  },
  {
    path: '/', target: 'ask-dublin-buddy', title: 'Ask Dublin Buddy',
    description: 'Open the assistant whenever you need a quick answer or help finding information on the site.',
  },
  {
    path: '/things-to-know', target: 'things-to-know', title: 'Things to know',
    description: 'Use the arrival checklist to keep track of the practical steps to take before and after you move.',
  },
  {
    path: '/', target: 'language-selection', title: 'Language selection',
    description: 'Use the language menu in the navigation to read the website in a language that works for you.',
  },
  {
    path: '/', target: 'badges-progress', title: 'Your badges and progress',
    description: 'Your progress is celebrated with badges. Sign in, then open your profile menu to see the badges you have earned.',
  },
]

function SiteTour({ onClose }) {
  const [stepIndex, setStepIndex] = useState(0)
  const location = useLocation()
  const navigate = useNavigate()
  const step = steps[stepIndex]

  useEffect(() => {
    if (location.pathname !== step.path) return undefined

    // After a page change the new page opens at the top first (App's scroll reset) and its sections may
    // still be loading, so wait a moment and keep looking for the target before scrolling to it.
    let target = null
    let tries = 0
    let timer = setTimeout(function find() {
      target = document.querySelector(`[data-site-tour="${step.target}"]`)
      if (!target) {
        if (++tries < 30) timer = setTimeout(find, 100)
        return
      }
      target.classList.add('site-tour-highlight')
      const behavior = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth'
      // a whole page (taller than the screen) starts from its top; anything smaller is centred
      if (target.offsetHeight > window.innerHeight * 0.8) {
        window.scrollTo({ top: Math.max(0, target.getBoundingClientRect().top + window.scrollY - 90), behavior })
      } else {
        target.scrollIntoView({ behavior, block: 'center' })
      }
    }, 60)

    return () => {
      clearTimeout(timer)
      target?.classList.remove('site-tour-highlight')
    }
  }, [location.pathname, step])

  useEffect(() => {
    function handleKeyDown(event) {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [onClose])

  function goToStep(index) {
    const nextStep = steps[index]
    setStepIndex(index)
    if (location.pathname !== nextStep.path) navigate(nextStep.path)
  }

  function finishTour() {
    earn('failte')
    onClose()
  }

  return createPortal(
    <aside
      id="site-tour-panel"
      className="site-tour"
      role="dialog"
      aria-modal="false"
      aria-label="Website tour"
      aria-live="polite"
      key={stepIndex}
    >
      <div className="site-tour-topline">
        <span>GETTING AROUND THE WEBSITE</span>
        <button type="button" className="site-tour-close" onClick={onClose} aria-label="Close tour">×</button>
      </div>

      <div className="site-tour-progress-wrap">
        <p className="site-tour-progress">Step {stepIndex + 1} of {steps.length}</p>
        <div className="site-tour-dots" role="img" aria-label={`Step ${stepIndex + 1} of ${steps.length}`}>
          {steps.map((item, index) => (
            <span key={item.target} className={index === stepIndex ? 'is-on' : index < stepIndex ? 'is-past' : ''} />
          ))}
        </div>
      </div>

      <h2>{step.title}</h2>
      <p className="site-tour-description">{step.description}</p>
      {stepIndex === steps.length - 1 && (
        <p className="site-tour-finish-message">You're ready to explore Dublin with confidence!</p>
      )}

      <div className="site-tour-controls">
        <button type="button" className="site-tour-skip" onClick={onClose}>Skip tour</button>
        <div className="site-tour-navigation">
          <button type="button" className="site-tour-back" onClick={() => goToStep(stepIndex - 1)} disabled={stepIndex === 0}>Back</button>
          {stepIndex < steps.length - 1 ? (
            <button type="button" className="site-tour-next" onClick={() => goToStep(stepIndex + 1)}>
              Next <span aria-hidden="true">→</span>
            </button>
          ) : (
            <button type="button" className="site-tour-next" onClick={finishTour}>Finish tour</button>
          )}
        </div>
      </div>
    </aside>,
    document.body
  )
}

export default SiteTour
