// src/utils/parseReply.js

/**
 * Parses the reply string from the API.
 * @param {string} replyString - The raw reply from the API
 * @returns {{ type: 'itinerary' | 'text', data?: object, content?: string }}
 */
export function parseReply(replyString) {
  if (!replyString) {
    return { type: 'text', content: '' };
  }

  try {
    const parsed = JSON.parse(replyString);
    if (parsed && parsed.trip_summary) {
      return { type: 'itinerary', data: parsed };
    }
    return { type: 'text', content: replyString };
  } catch {
    return { type: 'text', content: replyString };
  }
}

/**
 * Normalizes itinerary data to handle different JSON shapes
 * @param {object} data - Raw itinerary data
 * @returns {object} Normalized itinerary
 */
export function normalizeItinerary(data) {
  if (!data || typeof data !== 'object') return null;

  const result = {
    origin_city: undefined,
    destination_city: undefined,
    start_date: undefined,
    duration_days: undefined,
    group_type: undefined,
    budget_level: undefined,
    interests: undefined,
    pace: undefined,
    hotel_preferences: undefined,
    flights: {},
    hotels: {},
    itinerary: {},
  };

  // Handle format: { itinerary: { duration_days, group_type, destination_city, origin_city, activities: [...] } }
  if (data.itinerary && !data.trip_summary && !data.days) {
    const it = data.itinerary;
    result.origin_city = it.origin_city;
    result.destination_city = it.destination_city;
    result.duration_days = it.duration_days;
    result.group_type = it.group_type;
    result.budget_level = it.budget_level;
    
    // Handle activities array
    if (Array.isArray(it.activities)) {
      for (const dayActivity of it.activities) {
        if (!dayActivity || !dayActivity.day) continue;
        
        const label = `Day ${dayActivity.day}`;
        const activities = [];
        const links = {};
        
        if (Array.isArray(dayActivity.details)) {
          for (const detail of dayActivity.details) {
            if (detail?.activity) {
              activities.push(detail.activity);
            }
            if (detail?.links?.hotels) {
              links.hotels = detail.links.hotels;
            }
            if (detail?.links?.flights) {
              links.flights = detail.links.flights;
            }
            if (detail?.links?.activities) {
              links.activities = detail.links.activities;
            }
          }
        }
        
        result.itinerary[label] = { activities, links };
      }
    }
    
    return result;
  }

  // Handle standard format with trip_summary at root
  result.origin_city = data.origin_city || data.trip_summary?.origin_city || undefined;
  result.destination_city = data.destination_city || data.itinerary?.destination || data.trip_summary?.destination_city || undefined;
  result.start_date = data.start_date || data.trip_summary?.start_date || undefined;
  result.duration_days = data.duration_days || data.itinerary?.duration_days || data.trip_summary?.duration_days || undefined;
  result.group_type = data.group_type || data.trip_summary?.group_type || undefined;
  result.budget_level = data.budget_level || data.trip_summary?.budget_level || undefined;
  result.interests = data.interests || data.trip_summary?.interests || undefined;
  result.pace = data.pace || data.trip_summary?.pace || undefined;
  result.hotel_preferences = data.hotel_preferences || data.trip_summary?.hotel_preferences || undefined;

  // Handle flights and hotels
  if (data.flights) {
    result.flights = {
      needed: data.flights.needed,
      search_link: data.flights.search_link,
    };
  }
  if (data.hotels) {
    result.hotels = {
      search_link: data.hotels.search_link,
      area_recommendation: data.hotels.area_recommendation,
    };
  }

  // Handle different JSON structures for days
  if (data.itinerary && !Array.isArray(data.itinerary)) {
    const value = data.itinerary;
    const hasDayKeys = Object.keys(value).some(k => k.toLowerCase().includes('day'));
    const hasDaysArray = Array.isArray(value.days) && value.days.length > 0;

    if (hasDayKeys && !hasDaysArray) {
      for (const [label, details] of Object.entries(value)) {
        if (!details) continue;
        const activities = Array.isArray(details.activities) ? details.activities : [];
        const links = details.links || data.links || {};
        result.itinerary[label] = { activities, links };
      }
      return result;
    }

    if (hasDaysArray) {
      const daysArr = value.days;
      const globalLinks = data.links || {};
      for (const d of daysArr) {
        if (!d) continue;
        const label = d.day !== undefined ? `Day ${d.day}` : d.label || 'Day';
        const activities = Array.isArray(d.activities) ? d.activities : [];
        const links = d.links || globalLinks;
        result.itinerary[label] = { activities, links };
      }
      return result;
    }
  }

  // Handle format with trip_summary and days at root
  if (data.trip_summary && Array.isArray(data.days)) {
    const daysArr = data.days;
    const globalFlightLink = data.flights?.search_link;
    const globalHotelLink = data.hotels?.search_link;

    for (const d of daysArr) {
      if (!d) continue;
      const label = d.day !== undefined ? `Day ${d.day}` : d.label || 'Day';
      const activities = [];

      if (Array.isArray(d.activities)) {
        activities.push(...d.activities);
      } else if (Array.isArray(d.segments)) {
        for (const s of d.segments) {
          if (!s) continue;
          const desc = s.description || `${s.time_of_day || ''} – ${s.place_name || ''}`.trim();
          if (desc) activities.push(desc);
        }
      }

      const links = {
        flights: globalFlightLink,
        hotels: globalHotelLink,
        activities: Array.isArray(d.activities_links) && d.activities_links[0]?.url
          ? d.activities_links[0].url
          : undefined,
      };

      result.itinerary[label] = { activities, links };
    }
    return result;
  }

  return result;
}