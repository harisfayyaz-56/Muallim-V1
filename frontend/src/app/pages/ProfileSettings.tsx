import { useState, useEffect, useRef } from 'react';
import { Link, useNavigate } from 'react-router';
import { Camera, Save, User, Bell, Shield, GraduationCap, Globe, ChevronRight, AlertTriangle } from 'lucide-react';
import { Navbar } from '../components/Navbar';
import { Footer } from '../components/Footer';
import { AvatarUploader } from '../components/AvatarUploader';
import { AvatarDisplay } from '../components/AvatarDisplay';
import { getProfile, changePassword, setPassword, updateProfile, deleteAccount } from '../../api/profile';
import { validatePasswordStrength } from '../../utils/validation';
import defaultAvatar from '@/assets/def_avatar.avif';
import { Country, City } from 'country-state-city';
import { getAllTimezones } from 'countries-and-timezones';

const timezonesList = Object.values(getAllTimezones()).map(tz => {
  return {
    value: tz.name,
    label: `${tz.name} (UTC${tz.utcOffsetStr})`,
    offset: tz.utcOffset
  };
}).sort((a, b) => a.offset - b.offset || a.label.localeCompare(b.label));

const NAV_ITEMS = [
  { id: 'profile', label: 'Profile', icon: User },
  { id: 'notifications', label: 'Notifications', icon: Bell },
  { id: 'security', label: 'Security', icon: Shield },
  { id: 'teacher', label: 'Teacher Mode', icon: GraduationCap },
];

export function ProfileSettings() {
  const navigate = useNavigate();
  const [activeSection, setActiveSection] = useState('profile');
  const [teacherMode, setTeacherMode] = useState(false);
  const [hasTeacherProfile, setHasTeacherProfile] = useState(false);
  const [hasPassword, setHasPassword] = useState(true);
  const [passwordError, setPasswordError] = useState('');
  const [passwordSuccess, setPasswordSuccess] = useState('');
  const [selectedCountryCode, setSelectedCountryCode] = useState('AE');
  const [selectedCity, setSelectedCity] = useState('');
  const [form, setForm] = useState({
    firstName: '',
    lastName: '',
    email: '',
    bio: '',
    location: '',
    timezone: 'Asia/Dubai',
  });
  const [passwordForm, setPasswordForm] = useState({
    currentPassword: '',
    newPassword: '',
    confirmPassword: '',
  });
  const [saved, setSaved] = useState(false);
  const [saveError, setSaveError] = useState('');
  const [avatarPreview, setAvatarPreview] = useState(defaultAvatar);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [deleteError, setDeleteError] = useState('');
  const [isDeleting, setIsDeleting] = useState(false);

  const handleDeleteAccount = async () => {
    const token = localStorage.getItem('muallim_access_token');
    if (!token) return;
    setIsDeleting(true);
    setDeleteError('');
    try {
      await deleteAccount(token);
      localStorage.removeItem('muallim_access_token');
      localStorage.removeItem('muallim_refresh_token');
      window.location.href = '/';
    } catch (err: any) {
      setDeleteError(err.message || 'Failed to delete account');
      setIsDeleting(false);
    }
  };

  useEffect(() => {
    const token = localStorage.getItem('muallim_access_token');
    if (!token) return;
    (async () => {
      try {
        const profile = await getProfile(token);
        if (profile) {
          const loc = profile.location || '';
          setForm({
            firstName: profile.first_name || '',
            lastName: profile.last_name || '',
            email: profile.email || '',
            bio: profile.bio || '',
            location: loc,
            timezone: profile.timezone || 'Asia/Dubai',
          });
          const has_password = profile.has_password !== false;
          setHasPassword(has_password);
          setTeacherMode(profile.user_type === 'both' || profile.user_type === 'teacher');
          setHasTeacherProfile(profile.has_teacher_profile === true);
          // profile_picture may be absolute URL depending on backend
          const pic = (profile as any).profile_picture || (profile as any).profile_picture_url || null;
          if (pic) setAvatarPreview(pic);

          // Parse location into country and city
          const parts = loc.split(',');
          const cityPart = parts[0]?.trim() || '';
          const countryPart = parts[1]?.trim() || '';
          
          let foundCountry = Country.getAllCountries().find(c => 
            c.name.toLowerCase() === countryPart.toLowerCase() || 
            c.isoCode.toLowerCase() === countryPart.toLowerCase()
          );
          
          if (!foundCountry && cityPart) {
            const uaeCities = City.getCitiesOfCountry('AE');
            const inUae = uaeCities.some(c => c.name.toLowerCase() === cityPart.toLowerCase());
            if (inUae) {
              foundCountry = Country.getCountryByCode('AE');
            } else {
              foundCountry = Country.getCountryByCode('AE');
            }
          }
          
          const countryCode = foundCountry?.isoCode || 'AE';
          setSelectedCountryCode(countryCode);
          
          const countryCities = City.getCitiesOfCountry(countryCode);
          const foundCity = countryCities.find(c => c.name.toLowerCase() === cityPart.toLowerCase());
          setSelectedCity(foundCity ? foundCity.name : (cityPart || countryCities[0]?.name || ''));
        }
      } catch (err) {
        // ignore
      }
    })();
  }, []);

  const handleToggleTeacherMode = async () => {
    const token = localStorage.getItem('muallim_access_token');
    if (!token) return;

    if (!teacherMode) {
      // Enabling teacher mode
      if (!hasTeacherProfile) {
        // First time -> start onboarding
        navigate('/settings/teacher');
      } else {
        // Already have profile -> enable mode
        try {
          await updateProfile(token, { user_type: 'both' });
          setTeacherMode(true);
        } catch (err) {
          console.error('Failed to enable teacher mode:', err);
        }
      }
    } else {
      // Disabling teacher mode -> keep profile data, change user_type to student
      try {
        await updateProfile(token, { user_type: 'student' });
        setTeacherMode(false);
      } catch (err) {
        console.error('Failed to disable teacher mode:', err);
      }
    }
  };

  const handleSave = async () => {
    try {
      const token = localStorage.getItem('muallim_access_token');
      if (!token) throw new Error('Not authenticated');

      setSaveError('');
      await updateProfile(token, {
        first_name: form.firstName,
        last_name: form.lastName,
        bio: form.bio,
        location: form.location,
        timezone: form.timezone,
      });

      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    } catch (err: any) {
      setSaveError(err.message || 'Failed to save profile changes');
    }
  };

  const handleCountryChange = (countryCode: string) => {
    setSelectedCountryCode(countryCode);
    const countryCities = City.getCitiesOfCountry(countryCode);
    const defaultCity = countryCities[0]?.name || '';
    setSelectedCity(defaultCity);
    
    const countryName = Country.getCountryByCode(countryCode)?.name || '';
    const newLocation = defaultCity ? `${defaultCity}, ${countryName}` : countryName;
    setForm(prev => ({ ...prev, location: newLocation }));
  };

  const handleCityChange = (cityName: string) => {
    setSelectedCity(cityName);
    const countryName = Country.getCountryByCode(selectedCountryCode)?.name || '';
    const newLocation = `${cityName}, ${countryName}`;
    setForm(prev => ({ ...prev, location: newLocation }));
  };

  const countryOptions = Country.getAllCountries().map(c => ({
    value: c.isoCode,
    label: c.name
  }));

  const cities = City.getCitiesOfCountry(selectedCountryCode);
  const cityOptions = cities.map(c => ({
    value: c.name,
    label: c.name
  }));

  if (selectedCity && !cityOptions.some(opt => opt.value === selectedCity)) {
    cityOptions.unshift({ value: selectedCity, label: selectedCity });
  }

  return (
    <div className="min-h-screen bg-[#F8F6F1]">
      <Navbar isLoggedIn />

      <div className="pt-16">
        <div className="bg-[#0D1B2A] py-10">
          <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8">
            <h1 className="text-white" style={{ fontFamily: 'Fraunces, serif', fontWeight: 700, fontSize: '1.75rem' }}>
              Account Settings
            </h1>
            <p className="text-[#9CA3AF] mt-1 text-sm">Manage your profile, preferences, and account</p>
          </div>
        </div>

        <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
          <div className="flex flex-col md:flex-row gap-6">
            {/* Sidebar Nav */}
            <aside className="w-full md:w-52 shrink-0">
              <nav className="bg-white rounded-2xl border border-[rgba(13,27,42,0.06)] overflow-hidden">
                {NAV_ITEMS.map((item, i) => (
                  <button
                    key={item.id}
                    onClick={() => setActiveSection(item.id)}
                    className={`w-full flex items-center gap-3 px-4 py-3.5 text-sm transition-colors ${
                      i > 0 ? 'border-t border-[rgba(13,27,42,0.05)]' : ''
                    } ${activeSection === item.id ? 'bg-[#F8F6F1] text-[#0D1B2A]' : 'text-[#6B7280] hover:bg-[#F8F6F1] hover:text-[#0D1B2A]'}`}
                    style={{ fontWeight: activeSection === item.id ? 600 : 400 }}
                  >
                    <item.icon className="w-4 h-4" />
                    {item.label}
                    {item.id === 'teacher' && teacherMode && (
                      <span className="ml-auto w-2 h-2 bg-emerald-500 rounded-full" />
                    )}
                  </button>
                ))}
              </nav>
            </aside>

            {/* Content */}
            <div className="flex-1 min-w-0">
              {activeSection === 'profile' && (
                <div className="bg-white rounded-2xl border border-[rgba(13,27,42,0.06)]">
                  <div className="px-6 py-5 border-b border-[rgba(13,27,42,0.06)] rounded-t-2xl">
                    <h2 style={{ fontFamily: 'Fraunces, serif', fontWeight: 600, fontSize: '1.1rem', color: '#0D1B2A' }}>
                      Personal Information
                    </h2>
                    <p className="text-[#9CA3AF] text-xs mt-0.5">Your public profile information</p>
                  </div>

                  <div className="p-6 space-y-6">
                    {/* Avatar Section */}
                    <div className="pb-4 border-b border-[rgba(13,27,42,0.06)]">
                      <h3 className="text-[#0D1B2A] text-sm font-semibold mb-4">Profile Photo</h3>
                      <div className="flex items-start gap-6">
                        <AvatarDisplay
                          src={avatarPreview}
                          name={`${form.firstName} ${form.lastName}`}
                          size="lg"
                        />
                        <div className="flex-1">
                          <AvatarUploader
                            currentAvatarUrl={avatarPreview}
                            onUploadSuccess={(url) => {
                              setAvatarPreview(url);
                            }}
                            onUploadError={(error) => {
                              console.error('Avatar upload error:', error);
                            }}
                          />
                        </div>
                      </div>
                    </div>

                    {/* Name */}
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label className="block text-sm text-[#0D1B2A] mb-1.5" style={{ fontWeight: 500 }}>First Name</label>
                        <input
                          value={form.firstName}
                          onChange={e => setForm({...form, firstName: e.target.value})}
                          className="w-full px-4 py-2.5 rounded-xl border border-[rgba(13,27,42,0.15)] bg-white text-[#0D1B2A] focus:outline-none focus:ring-2 focus:ring-[#C8962A]/30 focus:border-[#C8962A] transition-all text-sm"
                        />
                      </div>
                      <div>
                        <label className="block text-sm text-[#0D1B2A] mb-1.5" style={{ fontWeight: 500 }}>Last Name</label>
                        <input
                          value={form.lastName}
                          onChange={e => setForm({...form, lastName: e.target.value})}
                          className="w-full px-4 py-2.5 rounded-xl border border-[rgba(13,27,42,0.15)] bg-white text-[#0D1B2A] focus:outline-none focus:ring-2 focus:ring-[#C8962A]/30 focus:border-[#C8962A] transition-all text-sm"
                        />
                      </div>
                    </div>

                    {/* Email */}
                    <div>
                      <label className="block text-sm text-[#0D1B2A] mb-1.5" style={{ fontWeight: 500 }}>Email Address</label>
                      <input
                        type="email"
                        value={form.email}
                        onChange={e => setForm({...form, email: e.target.value})}
                        className="w-full px-4 py-2.5 rounded-xl border border-[rgba(13,27,42,0.15)] bg-white text-[#0D1B2A] focus:outline-none focus:ring-2 focus:ring-[#C8962A]/30 focus:border-[#C8962A] transition-all text-sm"
                      />
                    </div>

                    {/* Bio */}
                    <div>
                      <label className="block text-sm text-[#0D1B2A] mb-1.5" style={{ fontWeight: 500 }}>Bio</label>
                      <textarea
                        value={form.bio}
                        onChange={e => setForm({...form, bio: e.target.value})}
                        rows={3}
                        className="w-full px-4 py-2.5 rounded-xl border border-[rgba(13,27,42,0.15)] bg-white text-[#0D1B2A] focus:outline-none focus:ring-2 focus:ring-[#C8962A]/30 focus:border-[#C8962A] transition-all text-sm resize-none"
                      />
                      <p className="text-right text-xs text-[#9CA3AF] mt-1">{form.bio.length}/500</p>
                    </div>

                    {/* Location */}
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      <SearchableSelect
                        label="Country"
                        value={selectedCountryCode}
                        options={countryOptions}
                        onChange={handleCountryChange}
                        placeholder="Select Country..."
                      />
                      <SearchableSelect
                        label="City"
                        value={selectedCity}
                        options={cityOptions}
                        onChange={handleCityChange}
                        placeholder="Select City..."
                      />
                    </div>

                    {/* Timezone */}
                    <div>
                      <SearchableSelect
                        label="Timezone"
                        value={form.timezone}
                        options={timezonesList}
                        onChange={(tz) => setForm(prev => ({ ...prev, timezone: tz }))}
                        placeholder="Select Timezone..."
                        icon={<Globe className="inline w-4 h-4 mr-1 text-[#9CA3AF]" />}
                      />
                      <p className="text-xs text-[#9CA3AF] mt-1">Session times will be displayed in this timezone</p>
                    </div>

                    {saveError && (
                      <div className="p-3 text-red-600 bg-red-50 border border-red-200 rounded-xl text-sm">
                        {saveError}
                      </div>
                    )}
                  </div>

                  <div className="px-6 py-4 bg-[#F8F6F1] border-t border-[rgba(13,27,42,0.06)] flex items-center justify-between rounded-b-2xl">
                    <p className="text-[#9CA3AF] text-xs">Changes are saved immediately</p>
                    <button
                      onClick={handleSave}
                      className={`flex items-center gap-2 px-5 py-2 rounded-xl text-sm transition-all duration-150 ${
                        saved ? 'bg-emerald-500 text-white' : 'bg-[#0D1B2A] hover:bg-[#1a2d45] text-white'
                      }`}
                      style={{ fontWeight: 600 }}
                    >
                      {saved ? '✓ Saved' : <><Save className="w-4 h-4" /> Save Changes</>}
                    </button>
                  </div>
                </div>
              )}

              {activeSection === 'notifications' && (
                <div className="bg-white rounded-2xl border border-[rgba(13,27,42,0.06)] overflow-hidden">
                  <div className="px-6 py-5 border-b border-[rgba(13,27,42,0.06)]">
                    <h2 style={{ fontFamily: 'Fraunces, serif', fontWeight: 600, fontSize: '1.1rem', color: '#0D1B2A' }}>Notifications</h2>
                  </div>
                  <div className="divide-y divide-[rgba(13,27,42,0.06)]">
                    {[
                      { label: 'Session reminders', desc: 'Reminder 24h and 1h before each session', defaultOn: true },
                      { label: 'New messages', desc: 'When a teacher sends you a message', defaultOn: true },
                      { label: 'Booking confirmations', desc: 'When a session is confirmed or cancelled', defaultOn: true },
                      { label: 'New teacher reviews', desc: 'When teachers you follow get new reviews', defaultOn: false },
                      { label: 'Platform updates', desc: 'New features and platform news', defaultOn: false },
                    ].map(notif => (
                      <NotifRow key={notif.label} {...notif} />
                    ))}
                  </div>
                </div>
              )}

              {activeSection === 'security' && (
                <div className="space-y-4">
                  <div className="bg-white rounded-2xl border border-[rgba(13,27,42,0.06)] overflow-hidden">
                    <div className="px-6 py-5 border-b border-[rgba(13,27,42,0.06)]">
                      <h2 style={{ fontFamily: 'Fraunces, serif', fontWeight: 600, fontSize: '1.1rem', color: '#0D1B2A' }}>
                        {hasPassword ? 'Change Password' : 'Set Password'}
                      </h2>
                    </div>
                    <div className="p-6 space-y-4">
                      {passwordError && (
                        <div className="p-3 bg-red-100 border border-red-300 text-red-800 rounded-lg text-sm">{passwordError}</div>
                      )}
                      {passwordSuccess && (
                        <div className="p-3 bg-green-100 border border-green-300 text-green-800 rounded-lg text-sm">{passwordSuccess}</div>
                      )}

                      {hasPassword && (
                        <div>
                          <label className="block text-sm text-[#0D1B2A] mb-1.5" style={{ fontWeight: 500 }}>Current Password</label>
                          <input
                            type="password"
                            placeholder="••••••••"
                            value={passwordForm.currentPassword}
                            onChange={e => setPasswordForm({...passwordForm, currentPassword: e.target.value})}
                            className="w-full px-4 py-2.5 rounded-xl border border-[rgba(13,27,42,0.15)] bg-white text-[#0D1B2A] focus:outline-none focus:ring-2 focus:ring-[#C8962A]/30 focus:border-[#C8962A] transition-all text-sm"
                          />
                        </div>
                      )}

                      <div>
                        <label className="block text-sm text-[#0D1B2A] mb-1.5" style={{ fontWeight: 500 }}>
                          {hasPassword ? 'New Password' : 'Password'}
                        </label>
                        <input
                          type="password"
                          placeholder="••••••••"
                          value={passwordForm.newPassword}
                          onChange={e => setPasswordForm({...passwordForm, newPassword: e.target.value})}
                          className="w-full px-4 py-2.5 rounded-xl border border-[rgba(13,27,42,0.15)] bg-white text-[#0D1B2A] focus:outline-none focus:ring-2 focus:ring-[#C8962A]/30 focus:border-[#C8962A] transition-all text-sm"
                        />
                      </div>

                      <div>
                        <label className="block text-sm text-[#0D1B2A] mb-1.5" style={{ fontWeight: 500 }}>Confirm Password</label>
                        <input
                          type="password"
                          placeholder="••••••••"
                          value={passwordForm.confirmPassword}
                          onChange={e => setPasswordForm({...passwordForm, confirmPassword: e.target.value})}
                          className="w-full px-4 py-2.5 rounded-xl border border-[rgba(13,27,42,0.15)] bg-white text-[#0D1B2A] focus:outline-none focus:ring-2 focus:ring-[#C8962A]/30 focus:border-[#C8962A] transition-all text-sm"
                        />
                      </div>

                      <button
                        onClick={async () => {
                          setPasswordError('');
                          setPasswordSuccess('');
                          if (!passwordForm.newPassword) {
                            setPasswordError('Please enter a password');
                            return;
                          }
                          const passwordErr = validatePasswordStrength(passwordForm.newPassword);
                          if (passwordErr) {
                            setPasswordError(passwordErr);
                            return;
                          }
                          if (passwordForm.newPassword !== passwordForm.confirmPassword) {
                            setPasswordError('Passwords do not match');
                            return;
                          }
                          try {
                            const token = localStorage.getItem('muallim_access_token');
                            if (!token) throw new Error('Not authenticated');

                            if (hasPassword) {
                              if (!passwordForm.currentPassword) {
                                setPasswordError('Please enter your current password');
                                return;
                              }
                              await changePassword(token, passwordForm.currentPassword, passwordForm.newPassword);
                            } else {
                              await setPassword(token, passwordForm.newPassword);
                            }
                            setPasswordSuccess('Password updated successfully!');
                            setHasPassword(true);
                            setPasswordForm({ currentPassword: '', newPassword: '', confirmPassword: '' });
                            setTimeout(() => setPasswordSuccess(''), 3000);
                          } catch (err: any) {
                            setPasswordError(err.message || 'Failed to update password');
                          }
                        }}
                        className="bg-[#0D1B2A] text-white px-5 py-2 rounded-xl text-sm hover:bg-[#1a2d45] transition-colors"
                        style={{ fontWeight: 600 }}
                      >
                        {hasPassword ? 'Update Password' : 'Set Password'}
                      </button>
                    </div>
                  </div>

                  <div className="bg-red-50 rounded-2xl border border-red-200 p-6">
                    <h3 className="text-red-800 flex items-center gap-2 mb-2" style={{ fontWeight: 600 }}>
                      <AlertTriangle className="w-4 h-4" /> Delete Account
                    </h3>
                    <p className="text-red-700 text-sm mb-4">Permanently delete your account and all associated data. This cannot be undone.</p>
                    <button 
                      onClick={() => setShowDeleteConfirm(true)}
                      className="px-4 py-2 border border-red-300 text-red-700 rounded-xl text-sm hover:bg-red-100 transition-colors"
                    >
                      Delete My Account
                    </button>

                    {showDeleteConfirm && (
                      <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#0D1B2A]/60 backdrop-blur-sm p-4">
                        <div className="bg-white rounded-3xl p-6 max-w-md w-full border border-[rgba(13,27,42,0.1)] shadow-2xl relative">
                          <h3 style={{ fontFamily: 'Fraunces, serif', fontWeight: 700, fontSize: '1.25rem', color: '#0D1B2A' }} className="mb-2">
                            Delete Account?
                          </h3>
                          <p className="text-[#6B7280] text-sm mb-6 leading-relaxed">
                            Are you absolutely sure you want to delete your account? This action is permanent, cannot be undone, and will delete all your settings, history, and profile details.
                          </p>
                          {deleteError && (
                            <p className="text-red-600 text-xs mb-4">{deleteError}</p>
                          )}
                          <div className="flex items-center justify-end gap-3">
                            <button
                              type="button"
                              onClick={() => setShowDeleteConfirm(false)}
                              disabled={isDeleting}
                              className="px-4 py-2 bg-[#F8F6F1] text-[#0D1B2A] rounded-xl text-sm hover:bg-[#F0ECE4] transition-colors"
                              style={{ fontWeight: 600 }}
                            >
                              Cancel
                            </button>
                            <button
                              type="button"
                              onClick={handleDeleteAccount}
                              disabled={isDeleting}
                              className="px-4 py-2 bg-red-600 text-white rounded-xl text-sm hover:bg-red-700 transition-colors flex items-center gap-1.5"
                              style={{ fontWeight: 600 }}
                            >
                              {isDeleting ? 'Deleting...' : 'Delete Permanently'}
                            </button>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}

              {activeSection === 'teacher' && (
                <div className="bg-white rounded-2xl border border-[rgba(13,27,42,0.06)] overflow-hidden">
                  <div className="px-6 py-5 border-b border-[rgba(13,27,42,0.06)]">
                    <h2 style={{ fontFamily: 'Fraunces, serif', fontWeight: 600, fontSize: '1.1rem', color: '#0D1B2A' }}>Teacher Mode</h2>
                    <p className="text-[#9CA3AF] text-xs mt-0.5">Enable to create a teacher profile and accept bookings</p>
                  </div>
                  <div className="p-6">
                    <div className="flex items-center justify-between p-4 bg-[#F8F6F1] rounded-xl mb-6">
                      <div>
                        <p className="text-[#0D1B2A] text-sm" style={{ fontWeight: 600 }}>Teacher Mode</p>
                        <p className="text-[#9CA3AF] text-xs mt-0.5">
                          {teacherMode ? 'Active — your profile is visible to students' : 'Disabled — your teacher profile is hidden'}
                        </p>
                      </div>
                      <button
                        onClick={handleToggleTeacherMode}
                        className={`relative w-12 h-6 rounded-full transition-colors duration-200 ${teacherMode ? 'bg-[#C8962A]' : 'bg-[#E5E0D8]'}`}
                      >
                        <div className={`absolute top-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform duration-200 ${teacherMode ? 'translate-x-6' : 'translate-x-0.5'}`} />
                      </button>
                    </div>

                    {teacherMode ? (
                      <Link to="/settings/teacher" className="flex items-center justify-between p-4 border border-[rgba(13,27,42,0.1)] rounded-xl hover:border-[#C8962A]/30 hover:bg-[#F8F6F1] transition-colors group">
                        <div className="flex items-center gap-3">
                          <div className="w-9 h-9 bg-[#C8962A]/15 rounded-lg flex items-center justify-center">
                            <GraduationCap className="w-5 h-5 text-[#C8962A]" />
                          </div>
                          <div>
                            <p className="text-[#0D1B2A] text-sm" style={{ fontWeight: 600 }}>Edit Teacher Profile</p>
                            <p className="text-[#9CA3AF] text-xs">Headline, bio, skills, pricing, availability</p>
                          </div>
                        </div>
                        <ChevronRight className="w-5 h-5 text-[#9CA3AF] group-hover:text-[#C8962A] transition-colors" />
                      </Link>
                    ) : (
                      <div className="text-center py-4">
                        <p className="text-[#9CA3AF] text-sm">Enable teacher mode to start accepting student bookings and earning from your expertise.</p>
                        <button
                          onClick={handleToggleTeacherMode}
                          className="mt-4 px-5 py-2 bg-[#0D1B2A] text-white rounded-xl text-sm hover:bg-[#1a2d45] transition-colors"
                          style={{ fontWeight: 600 }}
                        >
                          Enable Teacher Mode
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      <Footer />
    </div>
  );
}

function NotifRow({ label, desc, defaultOn }: { label: string; desc: string; defaultOn: boolean }) {
  const [on, setOn] = useState(defaultOn);
  return (
    <div className="px-6 py-4 flex items-center justify-between">
      <div>
        <p className="text-[#0D1B2A] text-sm" style={{ fontWeight: 500 }}>{label}</p>
        <p className="text-[#9CA3AF] text-xs mt-0.5">{desc}</p>
      </div>
      <button
        onClick={() => setOn(!on)}
        className={`relative w-11 h-6 rounded-full transition-colors duration-200 shrink-0 ml-4 ${on ? 'bg-[#C8962A]' : 'bg-[#E5E0D8]'}`}
      >
        <div className={`absolute top-0.5 w-5 h-5 bg-white rounded-full shadow transition-transform duration-200 ${on ? 'translate-x-5' : 'translate-x-0.5'}`} />
      </button>
    </div>
  );
}

function SearchableSelect({
  label,
  value,
  options,
  onChange,
  placeholder = "Search...",
  icon,
}: {
  label: string;
  value: string;
  options: { value: string; label: string }[];
  onChange: (value: string) => void;
  placeholder?: string;
  icon?: React.ReactNode;
}) {
  const [isOpen, setIsOpen] = useState(false);
  const [search, setSearch] = useState('');
  const containerRef = useRef<HTMLDivElement>(null);

  const filtered = options.filter(opt =>
    opt.label.toLowerCase().includes(search.toLowerCase()) ||
    opt.value.toLowerCase().includes(search.toLowerCase())
  );

  const selectedOption = options.find(opt => opt.value === value);

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setIsOpen(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  return (
    <div className="relative" ref={containerRef}>
      <label className="block text-sm text-[#0D1B2A] mb-1.5 font-medium flex items-center">
        {icon}
        {label}
      </label>
      <div
        onClick={() => {
          setIsOpen(!isOpen);
          setSearch('');
        }}
        className="w-full px-4 py-2.5 rounded-xl border border-[rgba(13,27,42,0.15)] bg-white text-[#0D1B2A] focus:outline-none focus:ring-2 focus:ring-[#C8962A]/30 focus:border-[#C8962A] transition-all text-sm cursor-pointer flex justify-between items-center"
      >
        <span className="truncate">{selectedOption ? selectedOption.label : placeholder}</span>
        <span className="text-[#9CA3AF] text-xs">▼</span>
      </div>

      {isOpen && (
        <div className="absolute z-50 w-full mt-1 bg-white border border-[rgba(13,27,42,0.15)] rounded-xl shadow-lg overflow-y-auto" style={{ maxHeight: '260px' }}>
          <div className="p-2 border-b border-[rgba(13,27,42,0.06)] sticky top-0 bg-white z-10 flex gap-2">
            <input
              type="text"
              autoFocus
              placeholder="Type to search..."
              value={search}
              onChange={e => setSearch(e.target.value)}
              className="w-full px-3 py-1.5 rounded-lg border border-[rgba(13,27,42,0.15)] focus:outline-none focus:border-[#C8962A] text-sm"
              onClick={e => e.stopPropagation()}
            />
            {search && (
              <button
                type="button"
                onClick={(e) => { e.stopPropagation(); setSearch(''); }}
                className="text-xs text-[#9CA3AF] hover:text-[#0D1B2A] px-1"
              >
                Clear
              </button>
            )}
          </div>
          <div className="py-1">
            {filtered.length === 0 ? (
              <div className="px-4 py-2 text-xs text-[#9CA3AF] text-center">No results found</div>
            ) : (
              filtered.map(opt => (
                <div
                  key={opt.value}
                  onClick={() => {
                    onChange(opt.value);
                    setIsOpen(false);
                    setSearch('');
                  }}
                  className={`px-4 py-2 text-sm hover:bg-[#F8F6F1] cursor-pointer ${opt.value === value ? 'bg-[#F8F6F1] text-[#C8962A]' : 'text-[#0D1B2A]'}`}
                  style={{ fontWeight: opt.value === value ? 600 : 400 }}
                >
                  {opt.label}
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}

