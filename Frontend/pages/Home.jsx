import './HomePage.css'
import HomeHero from './HomeHero'
import HomeFilm from './HomeFilm'
import HomeFaq from './HomeFaq'
import HomeStudent from './HomeStudent'

function Home({ onStartTour }) {
  return (
    <div className="fd-home">
      <HomeHero onStartTour={onStartTour} />
      <HomeStudent />
      <HomeFilm />
      <HomeFaq />
    </div>
  )
}

export default Home
