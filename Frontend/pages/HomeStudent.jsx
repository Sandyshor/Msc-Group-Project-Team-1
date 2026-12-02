import { Link } from 'react-router-dom'
import './HomeStudent.css'

const features = [
  { icon: '⌂', title: 'Explore Dublin districts', text: 'Discover Dublin districts and compare what each area offers.', to: '/districts' },
  { icon: '✦', title: 'Explore universities', text: 'Discover the universities based in Dublin.', to: '/campuses' },
  { icon: '◇', title: 'Explore places to visit in Dublin', text: 'Discover famous attractions and places to explore around the city.', to: '/attractions' },
]

export default function HomeStudent() {
  return (
    <>
      <section className="hs-problems" aria-labelledby="hs-why-title">
        <div className="hs-heading">
          <p>WHY DOES FIND MY DUBLIN EXIST?</p>
          <div className="hs-heading-copy">
            <h2 id="hs-why-title">A more confident start to student life in Dublin.</h2>
            <p>We created Find My Dublin for international students and students from Ireland who are new to the city. Explore districts that suit your budget and lifestyle, learn about Dublin, and use our matching tool to find neighbourhoods that fit your needs.</p>
          </div>
        </div>
        <div className="hs-features">
          {features.map((item) => (
            <Link className="hs-feature" to={item.to} key={item.title}>
              <span aria-hidden="true">{item.icon}</span>
              <h3>{item.title}</h3>
              <p>{item.text}</p>
              <span className="hs-feature-arrow" aria-hidden="true">→</span>
            </Link>
          ))}
        </div>
      </section>

      <section className="hs-match" aria-labelledby="hs-match-title">
        <div className="hs-section-intro">
          <p>HOW FIND MY DUBLIN WORKS</p>
          <h2 id="hs-match-title">Your preferences. Your neighbourhood. Your match.</h2>
        </div>
        <ol className="hs-steps">
          <li>
            <span>01</span>
            <h3>Tell us about you</h3>
            <p>Choose your university, accommodation budget, room preference and what matters most.</p>
          </li>
          <li>
            <span>02</span>
            <h3>We compare neighbourhoods</h3>
            <p>Your priorities are measured against rent, transport, safety and everyday amenities.</p>
          </li>
          <li>
            <span>03</span>
            <h3>Explore your results</h3>
            <p>Compare ranked areas, match scores and the reasons each neighbourhood fits you.</p>
          </li>
        </ol>
        <Link className="hs-match-link" to="/questionnaire">Explore the matching experience <span aria-hidden="true">→</span></Link>
      </section>

    </>
  )
}
