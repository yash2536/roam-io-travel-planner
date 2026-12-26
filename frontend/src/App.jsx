import React, {useState} from 'react';
import axios from 'axios';
import {MapContainer, TileLayer, Marker, Popup} from 'react-leaflet';
import L from 'leaflet';
import {Plane, MapPin, CalendarDays, Users, Wallet, Sparkles, Compass, Download, Save, Trash2, CloudSun, ArrowRight, LoaderCircle, Menu, X, Clock, Utensils, Hotel, TrainFront, ShieldCheck} from 'lucide-react';
import {PieChart, Pie, Cell, Tooltip, ResponsiveContainer} from 'recharts';

const API = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const preferences = ['Adventure','Nature & mountains','Beaches','Historical places','Religious places','Shopping','Food & culture','Luxury','Budget-friendly','Relaxation'];
const currency = n => `₹${Number(n||0).toLocaleString('en-IN',{maximumFractionDigits:0})}`;
const defaultForm = {start_location:'Indore, India',destination:'',budget:30000,days:4,travellers:2,travel_type:'Friends',preferences:['Nature & mountains','Food & culture'],transport:'Economical',accommodation:'Standard',start_date:'',additional_requirements:''};

function App(){
 const [form,setForm]=useState(defaultForm),[trip,setTrip]=useState(null),[loading,setLoading]=useState(false),[error,setError]=useState(''),[saved,setSaved]=useState([]),[weather,setWeather]=useState(null),[places,setPlaces]=useState([]),[placesMessage,setPlacesMessage]=useState(''),[placesLoading,setPlacesLoading]=useState(false),[weatherLoading,setWeatherLoading]=useState(false),[showSaved,setShowSaved]=useState(false),[menu,setMenu]=useState(false);
 const update=(key,value)=>setForm(p=>({...p,[key]:value}));
 React.useEffect(()=>{
  if(!trip?.destination)return;
  let active=true;
  setWeather(null);setPlaces([]);setPlacesMessage('');setWeatherLoading(true);setPlacesLoading(true);
  axios.get(`${API}/api/weather`,{params:{city:trip.destination}})
   .then(({data})=>{if(active)setWeather(data);})
   .catch(()=>{if(active)setWeather({error:'Live weather is temporarily unavailable. Please retry shortly.'});})
   .finally(()=>{if(active)setWeatherLoading(false);});
  axios.get(`${API}/api/places`,{params:{city:trip.destination}})
   .then(({data})=>{if(active){setPlaces(data.places||[]);setPlacesMessage(data.message||'');}})
   .catch(err=>{if(active)setPlacesMessage(err.response?.data?.detail||'Real-place recommendations are temporarily unavailable.');})
   .finally(()=>{if(active)setPlacesLoading(false);});
  return()=>{active=false;};
 },[trip?.destination]);
 const togglePref=p=>update('preferences',form.preferences.includes(p)?form.preferences.filter(x=>x!==p):[...form.preferences,p]);
 const generate=async e=>{e.preventDefault();setError('');setTrip(null);setLoading(true);try{const {data}=await axios.post(`${API}/api/plan`,form);data.start_location=form.start_location;data.input_budget=form.budget;setTrip(data);document.getElementById('results')?.scrollIntoView({behavior:'smooth'});}catch(err){setError(err.response?.data?.detail||'Could not generate your trip. Check that the backend is running.');}finally{setLoading(false);}};
 const save=async()=>{try{await axios.post(`${API}/api/trips`,{trip});alert('Trip saved successfully.');loadSaved();}catch{alert('Could not save trip.');}};
 const loadSaved=async()=>{try{const {data}=await axios.get(`${API}/api/trips`);setSaved(data);}catch{setSaved([]);}};
 const openSaved=async id=>{try{const {data}=await axios.get(`${API}/api/trips/${id}`);setTrip(data);setShowSaved(false);document.getElementById('results')?.scrollIntoView({behavior:'smooth'});}catch{alert('Could not open saved trip.');}};
 const removeSaved=async id=>{try{await axios.delete(`${API}/api/trips/${id}`);loadSaved();}catch{alert('Could not delete trip.');}};
 const getWeather=async()=>{if(!trip?.destination)return;setWeatherLoading(true);try{const {data}=await axios.get(`${API}/api/weather`,{params:{city:trip.destination}});setWeather(data);}catch{setWeather({error:'Weather data is temporarily unavailable.'});}finally{setWeatherLoading(false);}};
 const downloadPDF=async()=>{try{const res=await axios.post(`${API}/api/pdf`,{trip},{responseType:'blob'});const url=URL.createObjectURL(new Blob([res.data],{type:'application/pdf'}));const a=document.createElement('a');a.href=url;a.download='travel-itinerary.pdf';a.click();URL.revokeObjectURL(url);}catch{alert('PDF export failed.');}};
 const share=async()=>{const url=window.location.href;try{await navigator.clipboard.writeText(`${trip.title}\n${trip.summary}\n${url}`);alert('Trip summary copied.');}catch{alert('Clipboard unavailable in this browser.');}};
 const budgetData=trip?['transport','accommodation','food','activities','shopping','miscellaneous'].map(k=>({name:k[0].toUpperCase()+k.slice(1),value:Number(trip.budget?.[k]||0)})).filter(x=>x.value>0):[];
 const colors=['#0f766e','#38a169','#60a5fa','#f59e0b','#a78bfa','#94a3b8'];
 const coords=null;
 return <div className="app">
  <nav className="nav"><a className="brand" href="#"><span className="brand-icon"><Compass size={21}/></span> roam<span>.io</span></a><div className={`nav-links ${menu?'open':''}`}><a href="#how">How it works</a><a href="#planner">Plan a trip</a><button className="nav-saved" onClick={()=>{setShowSaved(!showSaved);loadSaved();}}>Saved trips</button></div><button className="menu-btn" onClick={()=>setMenu(!menu)}>{menu?<X/>:<Menu/>}</button></nav>
  <header className="hero"><div className="hero-overlay"></div><div className="hero-content"><div className="eyebrow"><Sparkles size={15}/> YOUR PERSONAL AI TRAVEL COMPANION</div><h1>Your Journey,<br/><em>Your Way.</em></h1><p>Thoughtful itineraries, smarter budgets, and unforgettable experiences. Tell us what you love — we'll help plan the rest.</p><a className="primary-btn" href="#planner">Plan my trip <ArrowRight size={18}/></a><div className="hero-note"><ShieldCheck size={15}/> Personalized plans · Budget-conscious · Easy to customize</div></div><div className="hero-stats"><div><strong>01</strong><span>Tell us your plans</span></div><div><strong>02</strong><span>Get your itinerary</span></div><div><strong>03</strong><span>Explore confidently</span></div></div></header>
  {showSaved&&<section className="saved-panel"><div className="section-head"><div><span className="eyebrow dark">YOUR COLLECTION</span><h2>Saved trips</h2></div><button className="icon-btn" onClick={()=>setShowSaved(false)}><X/></button></div>{saved.length===0?<p>No saved trips yet. Generate and save a trip to see it here.</p>:saved.map(s=><div className="saved-row" key={s.id}><button onClick={()=>openSaved(s.id)}><strong>{s.title}</strong><small>{s.destination} · {s.created_at?.slice(0,10)}</small></button><button className="icon-btn danger" onClick={()=>removeSaved(s.id)}><Trash2 size={17}/></button></div>)}</section>}
  <main>
   <section className="intro" id="how"><span className="eyebrow dark">TRAVEL, REIMAGINED</span><h2>Less planning stress.<br/><em>More journey.</em></h2><p>From the first idea to your day-by-day plan, everything you need for a better trip starts here.</p></section>
   <section className="planner-section" id="planner"><div className="planner-heading"><div><span className="eyebrow dark">LET'S MAKE IT HAPPEN</span><h2>Where would you like to go?</h2><p>Share a few details and let your next adventure take shape.</p></div><div className="step-pill"><span>✦</span> YOUR TRIP, YOUR RULES</div></div>
    <form className="planner-card" onSubmit={generate}>
     <div className="form-grid">
      <label className="field"><span><MapPin size={16}/> Starting location</span><input required value={form.start_location} onChange={e=>update('start_location',e.target.value)} placeholder="e.g. Mumbai, India"/></label>
      <label className="field"><span><Compass size={16}/> Destination</span><input required value={form.destination} onChange={e=>update('destination',e.target.value)} placeholder="Where do you want to go?"/></label>
      <label className="field"><span><Wallet size={16}/> Total budget (INR)</span><input type="number" min="1" required value={form.budget} onChange={e=>update('budget',Number(e.target.value))}/></label>
      <label className="field"><span><CalendarDays size={16}/> Travel duration (days)</span><input type="number" min="1" max="30" required value={form.days} onChange={e=>update('days',Number(e.target.value))}/></label>
      <label className="field"><span><Users size={16}/> Number of travellers</span><input type="number" min="1" max="50" required value={form.travellers} onChange={e=>update('travellers',Number(e.target.value))}/></label>
      <label className="field"><span><CalendarDays size={16}/> Start date (optional)</span><input type="date" value={form.start_date} onChange={e=>update('start_date',e.target.value)}/></label>
      <label className="field"><span><Users size={16}/> Travel type</span><select value={form.travel_type} onChange={e=>update('travel_type',e.target.value)}>{['Solo','Couple','Family','Friends','Business'].map(x=><option>{x}</option>)}</select></label>
      <label className="field"><span><TrainFront size={16}/> Transportation</span><select value={form.transport} onChange={e=>update('transport',e.target.value)}>{['Economical','Flight','Train','Bus','Car'].map(x=><option>{x}</option>)}</select></label>
      <label className="field"><span><Hotel size={16}/> Accommodation</span><select value={form.accommodation} onChange={e=>update('accommodation',e.target.value)}>{['Budget','Standard','Luxury'].map(x=><option>{x}</option>)}</select></label>
     </div>
     <div className="preference-area"><div className="field-title">What are you in the mood for?</div><p>Choose as many as you like.</p><div className="chips">{preferences.map(p=><button type="button" className={`chip ${form.preferences.includes(p)?'active':''}`} onClick={()=>togglePref(p)} key={p}>{form.preferences.includes(p)?'✓　':''}{p}</button>)}</div></div>
     <label className="field full-field"><span>Anything else we should know? (optional)</span><textarea rows="3" value={form.additional_requirements} onChange={e=>update('additional_requirements',e.target.value)} placeholder="Special needs, must-see places, pace of travel, dietary preferences..."/></label>
     {error&&<div className="error">{error}</div>}
     <button className="generate-btn" disabled={loading}>{loading?<><LoaderCircle className="spin"/> Creating your journey...</>:<><Sparkles size={19}/> Generate my trip <ArrowRight size={18}/></>}</button>
     <p className="privacy-note">Your plan uses estimated costs. Live fares, hotel availability and schedules are not guaranteed.</p>
    </form>
   </section>
   {trip&&<section className="results" id="results">
    <div className="result-top"><div><span className="eyebrow dark">YOUR ADVENTURE STARTS HERE</span><h2>{trip.title}</h2><p>{trip.summary}</p></div><div className="result-actions"><button className="outline-btn" onClick={save}><Save size={16}/> Save</button><button className="outline-btn" onClick={downloadPDF}><Download size={16}/> PDF</button><button className="outline-btn" onClick={share}>Share</button></div></div>
    <div className="notice"><ShieldCheck size={17}/> Costs and recommendations are AI-generated estimates. Confirm prices, bookings, opening hours and transport schedules with providers.</div>
    <div className="dashboard-grid">
     <article className="dash-card budget-card"><div className="card-title"><div><span className="eyebrow dark">MONEY, MADE CLEAR</span><h3>Budget overview</h3></div><Wallet/></div><div className="budget-total"><strong>{currency(trip.budget?.total)}</strong><span>estimated total</span></div><div className="budget-track"><div style={{width:`${Math.min(100,(trip.budget?.total/(trip.input_budget||form.budget))*100)}%`}}/></div><div className="budget-meta"><span>Budget: {currency(trip.input_budget||form.budget)}</span><strong>{currency(trip.budget?.remaining)} left</strong></div><div className="chart-wrap"><ResponsiveContainer width="100%" height={220}><PieChart><Pie data={budgetData} dataKey="value" nameKey="name" innerRadius={58} outerRadius={88} paddingAngle={3}>{budgetData.map((d,i)=><Cell key={d.name} fill={colors[i%colors.length]}/>)}</Pie><Tooltip formatter={v=>currency(v)}/></PieChart></ResponsiveContainer><div className="chart-legend">{budgetData.map((d,i)=><div key={d.name}><i style={{background:colors[i%colors.length]}}/><span>{d.name}</span><b>{currency(d.value)}</b></div>)}</div></div></article>
     <article className="dash-card detail-card"><span className="eyebrow dark">GETTING THERE & STAYING</span><div className="detail-line"><span className="detail-icon"><TrainFront/></span><div><small>Transport suggestion</small><p>{trip.transport_recommendation}</p></div></div><div className="detail-line"><span className="detail-icon"><Hotel/></span><div><small>Accommodation suggestion</small><p>{trip.accommodation_recommendation}</p></div></div><div className="detail-line"><span className="detail-icon"><CloudSun/></span><div><small>Best time to visit</small><p>{trip.best_time}</p></div></div><button className="text-btn" onClick={getWeather} disabled={weatherLoading}>{weatherLoading?'Updating live weather…':'Refresh live weather alert'} <ArrowRight size={16}/></button>{weather&&<div className="weather-box">{weather.error||<><b>{weather.location}{weather.country?`, ${weather.country}`:''}</b><p>{weather.current?.temperature_2m}°C · Wind {weather.current?.wind_speed_10m} km/h · Rain now {weather.current?.precipitation} mm</p><div className="weather-alerts">{(weather.alerts||[]).map((a,i)=><p className="weather-alert" key={i}>⚠ {a}</p>)}</div>{weather.alternative_activities?.length>0&&<><b>Weather-friendly alternatives</b><ul>{weather.alternative_activities.map((a,i)=><li key={i}>{a}</li>)}</ul></>}<small>Forecast updated: {weather.updated_at||'Latest available'} · Source: {weather.source}</small></>}</div>}</article>
    </div>
    <section className="places-section">
     <div className="section-head"><div><span className="eyebrow dark">REAL PLACES, REAL DISCOVERIES</span><h3>Places to visit in {trip.destination}</h3><p>Named attractions retrieved from OpenStreetMap. Check local access and opening details before visiting.</p></div><MapPin/></div>
     {placesLoading?<div className="map-placeholder">Finding real attractions near {trip.destination}…</div>:places.length>0?<div className="places-grid">{places.map((place,i)=><article className="place-card" key={`${place.name}-${i}`}><div className="place-number">{String(i+1).padStart(2,'0')}</div><div className="place-copy"><h4>{place.name}</h4><span className="place-category">{place.category}</span><p>{place.description}</p><a href={place.osm_url} target="_blank" rel="noreferrer">View map location <ArrowRight size={14}/></a></div></article>)}</div>:<div className="places-empty">{placesMessage||'No named attractions found. Try entering a more specific city or region.'}</div>}
     <small className="places-source">Place data © OpenStreetMap contributors · Real mapped features, not AI-invented recommendations.</small>
    </section>
    <div className="section-head itinerary-head"><div><span className="eyebrow dark">THE GOOD PART</span><h3>Your day-by-day itinerary</h3></div><span className="day-count">{trip.days?.length||0} DAYS</span></div>
    <div className="days">{(trip.days||[]).map(day=><article className="day-card" key={day.day}><div className="day-label"><span>DAY</span><strong>{String(day.day).padStart(2,'0')}</strong><small>{day.date}</small></div><div className="day-content">{['morning','afternoon','evening'].map(slot=><div className="time-block" key={slot}><div className="time-label"><Clock size={15}/>{slot}</div><div>{(day[slot]||[]).map((a,i)=><div className="activity" key={i}><strong>{a.place}</strong><p>{a.activity}</p><small>{a.duration} · Est. {currency(a.cost)}</small></div>)}</div></div>)}<div className="day-extra"><span><Utensils size={15}/> {day.food}</span><span><TrainFront size={15}/> {day.local_transport}</span></div><div className="day-cost">Daily estimate <strong>{currency(day.estimated_cost)}</strong></div></div></article>)}</div>
    <div className="dashboard-grid bottom-grid"><article className="dash-card"><span className="eyebrow dark">LOCAL FLAVOURS</span><h3>Food to explore</h3>{(trip.restaurants||[]).map((r,i)=><div className="recommendation" key={i}><Utensils/><div><strong>{r.name}</strong><p>{r.description}</p><small>Estimated: {currency(r.estimated_cost)}</small></div></div>)}</article><article className="dash-card"><span className="eyebrow dark">TRAVEL SMART</span><h3>Tips for the road</h3>{(trip.travel_tips||[]).map((t,i)=><div className="tip" key={i}><span>0{i+1}</span><p>{t}</p></div>)}</article></div>
    <div className="map-card"><div className="section-head"><div><span className="eyebrow dark">FIND YOUR WAY</span><h3>Explore your destination</h3><p>Map centred on your destination. Search or zoom to explore nearby places.</p></div><MapPin/></div><DestinationMap destination={trip.destination}/></div>
   </section>}
  </main>
  <footer><a className="brand" href="#"><span className="brand-icon"><Compass size={19}/></span> roam<span>.io</span></a><p>Explore More. Worry Less.</p><small>Roam.io · Live weather by Open-Meteo · Place data © OpenStreetMap contributors.</small></footer>
 </div>;
}

function DestinationMap({destination}){
 const [point,setPoint]=useState(null),[busy,setBusy]=useState(true),[err,setErr]=useState('');
 React.useEffect(()=>{let active=true;fetch(`https://nominatim.openstreetmap.org/search?format=json&limit=1&q=${encodeURIComponent(destination)}`).then(r=>r.json()).then(d=>{if(active&&d[0])setPoint([Number(d[0].lat),Number(d[0].lon)]);else if(active)setErr('Could not locate this destination.');}).catch(()=>active&&setErr('Map location unavailable.')).finally(()=>active&&setBusy(false));return()=>{active=false}},[destination]);
 if(busy)return <div className="map-placeholder">Loading destination map…</div>;
 if(!point)return <div className="map-placeholder">{err}</div>;
 return <MapContainer center={point} zoom={11} scrollWheelZoom={true} style={{height:360,width:'100%',borderRadius:16}}><TileLayer attribution='&copy; OpenStreetMap contributors' url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"/><Marker position={point}><Popup>{destination}</Popup></Marker></MapContainer>;
}
export default App;
