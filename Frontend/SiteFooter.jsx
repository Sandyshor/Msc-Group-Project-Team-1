// Site-wide footer: brand and call to action, three columns of links, and a bottom bar
import { Link } from 'react-router-dom'
import BrandLogo from './BrandLogo'
import './SiteFooter.css'

const COLUMNS = [
  ['Explore', [['/districts', 'Explore districts'], ['/campuses', 'Universities'], ['/attractions', 'Famous attractions']]],
  ['Get started', [['/questionnaire', 'Find my match'], ['/things-to-know', 'Things to know'], ['/login', 'Log in']]],
  ['Help', [['/contact', 'Contact us'], ['/privacy', 'Privacy policy'], ['/terms', 'Terms of use']]],
]

// A footer link to the page already open still goes back to its top
const toTop = () => window.scrollTo({ top: 0, left: 0, behavior: 'instant' })

export default function SiteFooter() {
  return (
    <footer className="site-footer">
      <svg className="sf-wave" viewBox="0 0 1440 60" preserveAspectRatio="none" aria-hidden="true">
        <path d="M0 34C240 6 480 58 720 34s480-30 720-6" />
      </svg>
      <div className="sf-top">
        <div className="sf-brand">
          <BrandLogo className="sf-logo" ariaLabel="Find My Dublin home" />
          <p>Helping international students find the right neighbourhood, settle in, and feel at home in Dublin.</p>
        </div>
        {COLUMNS.map(([title, links]) => (
          <nav key={title} className="sf-col" aria-label={title}>
            <h2>{title}</h2>
            <ul>{links.map(([to, label]) => <li key={to}><Link to={to} onClick={toTop}>{label}</Link></li>)}</ul>
          </nav>
        ))}
      </div>
      <div className="sf-bottom">
        <p>&copy; {new Date().getFullYear()} Find My Dublin · Built by the Crib Crew</p>
        <p className="sf-made">Made with <span aria-hidden="true">☘</span><span className="sr-only">love</span> in Dublin</p>
      </div>
    </footer>
  )
}
