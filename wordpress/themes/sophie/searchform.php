<?php if (!defined('ABSPATH')) { exit; } $sid = wp_unique_id('s-'); ?>
<form role="search" method="get" class="search-form" action="<?php echo esc_url(home_url('/')); ?>">
  <label class="screen-reader-text" for="<?php echo esc_attr($sid); ?>">Search for:</label>
  <input type="search" id="<?php echo esc_attr($sid); ?>" class="search-field" placeholder="Search ideas, rooms, gifts…" value="<?php echo esc_attr(get_search_query()); ?>" name="s">
  <button type="submit" class="btn">Search</button>
</form>
