<?php if (!defined('ABSPATH')) { exit; } get_header(); ?>
<div class="wrap section">
  <header class="page-head">
    <p class="eyebrow">Search</p>
    <h1 class="page-title"><?php echo esc_html(get_search_query() ? sprintf('Results for “%s”', get_search_query()) : 'Search'); ?></h1>
    <div class="page-search"><?php get_search_form(); ?></div>
  </header>
  <?php get_template_part('template-parts/grid'); ?>
</div>
<?php get_footer();
