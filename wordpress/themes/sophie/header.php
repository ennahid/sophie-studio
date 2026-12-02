<?php if (!defined('ABSPATH')) { exit; } ?><!doctype html>
<html <?php language_attributes(); ?>>
<head>
<meta charset="<?php bloginfo('charset'); ?>">
<meta name="viewport" content="width=device-width, initial-scale=1">
<?php wp_head(); ?>
</head>
<body <?php body_class(); ?>>
<?php wp_body_open(); ?>
<a class="skip-link" href="#main">Skip to content</a>
<header class="site-header">
  <div class="header-inner wrap">
    <button class="icon-btn menu-toggle" type="button" aria-controls="site-nav" aria-expanded="false" aria-label="Open menu">
      <svg width="22" height="22" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h18M3 12h18M3 18h18" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>
    </button>
    <a class="brand" href="<?php echo esc_url(home_url('/')); ?>" rel="home" aria-label="<?php echo esc_attr(get_bloginfo('name')); ?>, home">
      <?php if (has_custom_logo()) :
          $logo_id = (int) get_theme_mod('custom_logo');
          echo wp_get_attachment_image($logo_id, 'full', false, ['class' => 'brand-logo', 'alt' => get_bloginfo('name'), 'data-pin-nopin' => 'true', 'fetchpriority' => 'high']);
      else : ?>
        <picture>
          <source srcset="<?php echo esc_url(SOPHIE_THEME_URI . '/assets/img/logo.webp'); ?>" type="image/webp">
          <img class="brand-logo" src="<?php echo esc_url(SOPHIE_THEME_URI . '/assets/img/logo.png'); ?>" width="392" height="300" alt="<?php echo esc_attr(get_bloginfo('name')); ?>" fetchpriority="high" data-pin-nopin="true">
        </picture>
      <?php endif; ?>
    </a>
    <button class="icon-btn search-toggle" type="button" aria-controls="site-search" aria-expanded="false" aria-label="Search">
      <svg width="21" height="21" viewBox="0 0 24 24" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M15.5 15.5 21 21" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/></svg>
    </button>
  </div>
  <nav id="site-nav" class="site-nav" aria-label="Main">
    <div class="wrap">
      <?php wp_nav_menu(['theme_location' => 'primary', 'container' => false, 'fallback_cb' => 'sophie_menu_fallback', 'depth' => 2]); ?>
    </div>
  </nav>
  <div id="site-search" class="site-search" hidden>
    <div class="wrap"><?php get_search_form(); ?></div>
  </div>
</header>
<main id="main" class="site-main">
