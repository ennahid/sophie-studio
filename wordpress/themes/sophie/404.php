<?php if (!defined('ABSPATH')) { exit; } get_header(); ?>
<div class="wrap section narrow center">
  <img src="<?php echo esc_url(SOPHIE_THEME_URI . '/assets/img/bow.png'); ?>" width="120" height="97" alt="" data-pin-nopin="true">
  <h1 class="page-title">This page has wandered off</h1>
  <p>Try a search, or start from one of the latest ideas below.</p>
  <div class="page-search"><?php get_search_form(); ?></div>
</div>
<?php
$latest = new WP_Query(['posts_per_page' => 3, 'ignore_sticky_posts' => true, 'no_found_rows' => true]);
if ($latest->have_posts()) : ?>
<div class="wrap section"><div class="grid grid-3">
  <?php while ($latest->have_posts()) : $latest->the_post(); get_template_part('template-parts/card'); endwhile; wp_reset_postdata(); ?>
</div></div>
<?php endif; get_footer();
